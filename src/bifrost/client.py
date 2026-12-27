"""Container-side request creation, correlation and polling."""
import os
import time
from datetime import timedelta
from pathlib import Path

from .config import ClientConfig
from .git_transport import GitError, GitTransport
from .protocol import (Claim, Request, Response, check_id, load_private, load_public,
                       new_id, now, sign, verify, RESPONSE_LIMIT)


class WaitTimeout(TimeoutError):
    pass


class Client:
    def __init__(self, cfg: ClientConfig):
        self.cfg = cfg
        self.git = GitTransport(cfg.git.remote, cfg.git.cache, cfg.git.base)
        self.private = load_private(cfg.private_key)
        self.public = load_public(cfg.gateway_public_key)
        self.state = Path(cfg.state_dir)
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)

    def submit(self, server, tool=None, arguments=None, timeout=60, lifetime=600):
        request = Request(request_id=new_id(), client_id=self.cfg.client_id,
                          created_at=now(), expires_at=now() + timedelta(seconds=lifetime),
                          operation="tools/call" if tool else "tools/list", server=server,
                          tool=tool, arguments=arguments or {}, timeout_seconds=timeout)
        data = sign(request, "request", self.private)
        path = self.state / (request.request_id + ".json")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # The saved envelope permits explicit resume even when push outcome is ambiguous.
        try:
            self.git.submit(request.request_id, data)
        except GitError as exc:
            raise GitError(f"submission uncertain; retain {request.request_id}") from exc
        return request.request_id

    def resume_submit(self, rid):
        raw = (self.state / (check_id(rid) + ".json")).read_bytes()
        if rid in self.git.refs():
            self.status(rid)
            return
        self.git.submit(rid, raw)

    def status(self, rid):
        local = (self.state / (check_id(rid) + ".json")).read_bytes()
        tip = self.git.head(rid)
        initial, files = self.git.inspect(tip)
        if files["request.json"] != local:
            raise ValueError("request identity mismatch")
        if "claim.json" not in files:
            return None
        claim = verify(files["claim.json"], "claim", self.public, Claim)
        if claim.request_id != rid or claim.request_commit_sha != initial:
            raise ValueError("claim correlation mismatch")
        if "response.json" not in files:
            return None
        response = verify(files["response.json"], "response", self.public, Response, RESPONSE_LIMIT)
        if response.request_id != rid or response.request_commit_sha != initial:
            raise ValueError("response correlation mismatch")
        return response

    def wait(self, rid, timeout=None):
        deadline = time.monotonic() + (self.cfg.wait_timeout if timeout is None else timeout)
        while True:
            try:
                result = self.status(rid)
                if result is not None:
                    return result
            except GitError:
                # Availability errors are retried; integrity exceptions are not.
                pass
            remain = deadline - time.monotonic()
            if remain <= 0:
                raise WaitTimeout(f"wait expired; resume with {rid}")
            time.sleep(min(self.cfg.poll_interval, remain))
