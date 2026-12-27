"""External polling daemon, with a single durable execution owner."""
import asyncio
import fcntl
import logging
from pathlib import Path

from .config import GatewayConfig
from .executor import execute
from .git_transport import GitError, GitTransport
from .ledger import Ledger
from .policy import Denied, Policy
from .protocol import (Claim, Request, Response, decode, load_private, load_public,
                       now, sign, verify, REQUEST_LIMIT, RESPONSE_LIMIT)

log = logging.getLogger(__name__)


class Gateway:
    def __init__(self, cfg: GatewayConfig, executor=execute):
        self.cfg = cfg
        self.policy = Policy(cfg)
        self.git = GitTransport(cfg.git.remote, cfg.git.cache, cfg.git.base)
        self.key = load_private(cfg.private_key)
        self.public = self.key.public_key()
        self.clients = {name: load_public(path) for name, path in cfg.clients.items()}
        self.executor = executor
        Path(cfg.ledger).parent.mkdir(parents=True, exist_ok=True)
        self.lock = open(cfg.ledger + ".lock", "a")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close()
            raise RuntimeError("another gateway owns the ledger")
        self.ledger = Ledger(cfg.ledger)

    def close(self):
        self.ledger.close()
        self.lock.close()

    def verify_request(self, rid, files):
        # Untrusted client_id only selects a configured verification key.
        obj = decode(files["request.json"], REQUEST_LIMIT)
        client_id = obj["payload"]["client_id"]
        if client_id not in self.clients:
            raise Denied("unknown client")
        req = verify(files["request.json"], "request", self.clients[client_id], Request)
        if req.request_id != rid:
            raise Denied("branch identity mismatch")
        if (req.created_at - now()).total_seconds() > 60:
            raise Denied("request timestamp in future")
        return req

    def check_claim(self, rid, initial, files):
        claim = verify(files["claim.json"], "claim", self.public, Claim)
        if claim.request_id != rid or claim.request_commit_sha != initial:
            raise Denied("claim correlation mismatch")
        if claim.gateway_id != self.cfg.gateway_id:
            raise Denied("unknown gateway claim")
        return claim

    def terminal(self, rid, sha, status, result=None, error=None):
        response = Response(request_id=rid, request_commit_sha=sha, status=status,
                            completed_at=now(), result=result, error=error)
        raw = sign(response, "response", self.key)
        if len(raw) > RESPONSE_LIMIT:
            raise Denied("oversize signed response")
        return raw

    def publish(self, rid, row, tip, files):
        if tip != row["claim_sha"]:
            raise Denied("claim head mismatch")
        raw = row["response"]
        sha = self.git.commit(tip, {**files, "response.json": raw}, "Respond " + rid)
        self.git.push(rid, sha)
        self.ledger.transition(rid, "STORED", "PUBLISHED", response_sha=sha)

    async def process(self, rid):
        tip = self.git.head(rid)
        initial, files = self.git.inspect(tip)
        req = self.verify_request(rid, files)
        row = self.ledger.get(rid)
        if row and row["request_sha"] != initial:
            raise Denied("request commit changed")
        if "response.json" in files:
            self.check_claim(rid, initial, files)
            response = verify(files["response.json"], "response", self.public, Response,
                              RESPONSE_LIMIT)
            if response.request_id != rid or response.request_commit_sha != initial:
                raise Denied("response correlation mismatch")
            if row and row["state"] == "STORED":
                if row["response"] != files["response.json"] or row["claim_sha"] != self.git.parent(tip):
                    raise Denied("published response differs from ledger")
                self.ledger.transition(rid, "STORED", "PUBLISHED", response_sha=tip)
            return
        if "claim.json" in files:
            self.check_claim(rid, initial, files)
            if row is None:
                # A crash after claiming but before local persistence is ambiguous.
                self.ledger.claim(rid, initial, tip)
                self.ledger.transition(rid, "CLAIMED", "STORED",
                                       self.terminal(rid, initial, "UNCERTAIN",
                                                     error="claim without durable local state"))
            elif row["claim_sha"] != tip:
                raise Denied("claim changed")
        else:
            if row is not None:
                raise Denied("claim missing")
            # Initial request must have one parent on the configured base history.
            base = self.git.fetch(self.cfg.git.base)
            self.git.run("merge-base", "--is-ancestor", self.git.parent(initial), base)
            claim = Claim(request_id=rid, request_commit_sha=initial,
                          gateway_id=self.cfg.gateway_id, claimed_at=now())
            files = {**files, "claim.json": sign(claim, "claim", self.key)}
            claimed = self.git.commit(tip, files, "Claim " + rid)
            self.git.push(rid, claimed)
            self.ledger.claim(rid, initial, claimed)
            tip = claimed
        row = self.ledger.get(rid)
        if row["state"] == "PUBLISHED":
            raise Denied("published response removed")
        if row["state"] == "EXECUTING":
            self.ledger.transition(rid, "EXECUTING", "STORED",
                                   self.terminal(rid, initial, "UNCERTAIN",
                                                 error="prior execution outcome unknown"))
        elif row["state"] == "CLAIMED":
            if req.expires_at <= now():
                raw = self.terminal(rid, initial, "EXPIRED", error="request expired")
                self.ledger.transition(rid, "CLAIMED", "STORED", raw)
            else:
                try:
                    approval = self.policy.authorize(req)
                except Denied:
                    raw = self.terminal(rid, initial, "REJECTED", error="policy denied request")
                    self.ledger.transition(rid, "CLAIMED", "STORED", raw)
                else:
                    self.ledger.transition(rid, "CLAIMED", "EXECUTING")
                    try:
                        if req.operation == "tools/list":
                            # Discover from the approved contract rather than exposing upstream inventory.
                            result = {"tools": [{"name": t.name, "description": t.description,
                                                 "inputSchema": t.input_schema} for t in approval]}
                        else:
                            remaining = (req.expires_at - now()).total_seconds()
                            async with asyncio.timeout(min(req.timeout_seconds, max(0, remaining))):
                                result = await self.executor(self.cfg.servers[req.server], req)
                            result = self.policy.filter_result(result, approval)
                        raw = self.terminal(rid, initial, "SUCCESS", result=result)
                    except Denied:
                        raw = self.terminal(rid, initial, "FAILED", error="result rejected")
                    except Exception:
                        raw = self.terminal(rid, initial, "UNCERTAIN",
                                            error="upstream outcome unknown")
                    self.ledger.transition(rid, "EXECUTING", "STORED", raw)
        row = self.ledger.get(rid)
        if row["state"] == "STORED":
            self.publish(rid, row, tip, files)

    async def _safe_process(self, rid):
        try:
            await self.process(rid)
        except Exception as exc:
            # Untrusted bytes and credentials never appear in the log.
            log.warning("request %s not processed (%s)", rid, type(exc).__name__)

    def pending(self):
        for rid, tip in self.git.refs().items():
            row = self.ledger.get(rid)
            if row and row["state"] == "PUBLISHED" and row["response_sha"] == tip:
                continue
            yield rid

    async def scan(self):
        semaphore = asyncio.Semaphore(self.cfg.max_concurrent_requests)

        async def bounded(rid):
            async with semaphore:
                await self._safe_process(rid)

        await asyncio.gather(*(bounded(rid) for rid in self.pending()))

    async def run(self, once=False):
        if once:
            await self.scan()
            return
        active = {}
        try:
            while True:
                active = {rid: task for rid, task in active.items() if not task.done()}
                try:
                    for rid in self.pending():
                        if len(active) >= self.cfg.max_concurrent_requests:
                            break
                        if rid not in active:
                            active[rid] = asyncio.create_task(self._safe_process(rid))
                except GitError:
                    log.warning("Git polling unavailable")
                await asyncio.sleep(self.cfg.poll_interval)
        finally:
            # Cancel in-flight work on shutdown. The persisted EXECUTING state
            # prevents automatic replay on restart.
            for task in active.values():
                task.cancel()
            await asyncio.gather(*active.values(), return_exceptions=True)
