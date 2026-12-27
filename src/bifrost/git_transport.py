"""Native Git object transport; never check out a request tree."""
import os
import subprocess
import uuid
from pathlib import Path

from .protocol import SHA_RE, branch, REQUEST_LIMIT, RESPONSE_LIMIT

FILES = {"request.json", "claim.json", "response.json"}


class GitError(RuntimeError):
    pass


class IntegrityError(ValueError):
    pass


class GitTransport:
    def __init__(self, remote: str, repo: str, base: str = "main"):
        self.repo = Path(repo).resolve()
        self.remote = remote
        self.base = base
        if not self.repo.exists():
            self.repo.mkdir(parents=True)
            self.run("init", "--bare")
        if self.run("rev-parse", "--is-bare-repository").strip() != b"true":
            raise GitError("transport needs a bare repo")
        self.run("check-ref-format", "refs/heads/" + base)

    def run(self, *args, data=None, timeout=60):
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0",
               "GIT_AUTHOR_NAME": "Bifrost", "GIT_AUTHOR_EMAIL": "bifrost@localhost",
               "GIT_COMMITTER_NAME": "Bifrost", "GIT_COMMITTER_EMAIL": "bifrost@localhost",
               "GIT_CONFIG_NOSYSTEM": "1"}
        try:
            p = subprocess.run(["git", "-C", str(self.repo), "-c", "core.hooksPath=/dev/null",
                                "-c", "protocol.ext.allow=never", *args],
                               input=data, capture_output=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired as e:
            raise GitError("Git command timed out") from e
        if p.returncode:
            raise GitError("Git operation failed: " + args[0])
        return p.stdout

    def refs(self) -> dict[str, str]:
        raw = self.run("ls-remote", "--heads", "--", self.remote, "refs/heads/feature/REQ-*")
        if len(raw) > 2 * 1024 * 1024:
            raise GitError("too many request refs")
        result = {}
        for line in raw.decode().splitlines():
            sha, ref = line.split("\t", 1)
            name = ref.removeprefix("refs/heads/feature/")
            try:
                branch(name)
            except ValueError:
                continue
            if SHA_RE.fullmatch(sha):
                result[name] = sha
        return result

    def fetch(self, ref: str) -> str:
        self.run("check-ref-format", "refs/heads/" + ref)
        temp_ref = "refs/bifrost/fetch/" + uuid.uuid4().hex
        self.run("fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                 "--", self.remote, "refs/heads/" + ref + ":" + temp_ref)
        try:
            sha = self.run("rev-parse", temp_ref + "^{commit}").decode().strip()
        finally:
            self.run("update-ref", "-d", temp_ref)
        if not SHA_RE.fullmatch(sha):
            raise GitError("invalid object ID")
        return sha

    def head(self, request_id: str) -> str:
        return self.fetch(branch(request_id))

    def parent(self, sha: str) -> str:
        if not SHA_RE.fullmatch(sha):
            raise GitError("invalid commit ID")
        parts = self.run("rev-list", "--parents", "-n", "1", sha).decode().split()
        if len(parts) != 2:
            raise IntegrityError("expected single parent")
        return parts[1]

    def tree(self, sha: str) -> dict[str, bytes]:
        if not SHA_RE.fullmatch(sha):
            raise GitError("invalid commit ID")
        entries = self.run("ls-tree", "-z", sha).split(b"\0")
        values = {}
        for entry in entries:
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            mode, typ, obj = meta.decode().split()
            filename = name.decode()
            if filename not in FILES or mode != "100644" or typ != "blob":
                raise IntegrityError("unexpected tree entry")
            limit = RESPONSE_LIMIT if filename == "response.json" else REQUEST_LIMIT
            size = int(self.run("cat-file", "-s", obj))
            if size > limit:
                raise IntegrityError("oversized Git blob")
            values[filename] = self.run("cat-file", "blob", obj)
        return values

    def commit(self, parent: str, files: dict[str, bytes], message: str) -> str:
        if not SHA_RE.fullmatch(parent) or set(files) - FILES:
            raise GitError("unexpected commit input")
        rows = []
        for name, content in sorted(files.items()):
            limit = RESPONSE_LIMIT if name == "response.json" else REQUEST_LIMIT
            if len(content) > limit:
                raise GitError("oversized envelope")
            sha = self.run("hash-object", "-w", "--stdin", data=content).decode().strip()
            rows.append(f"100644 blob {sha}\t{name}\n".encode())
        tree = self.run("mktree", data=b"".join(rows)).decode().strip()
        return self.run("commit-tree", tree, "-p", parent, "-m", message).decode().strip()

    def push(self, request_id: str, sha: str):
        if not SHA_RE.fullmatch(sha):
            raise GitError("invalid commit ID")
        self.run("push", "--porcelain", "--", self.remote,
                 f"{sha}:refs/heads/{branch(request_id)}")

    def submit(self, request_id: str, raw: bytes) -> str:
        if request_id in self.refs():
            raise GitError("request branch already exists")
        base = self.fetch(self.base)
        sha = self.commit(base, {"request.json": raw}, "Submit " + request_id)
        try:
            self.push(request_id, sha)
        except GitError:
            if self.head(request_id) != sha:
                raise
        return sha

    def inspect(self, tip: str) -> tuple[str, dict[str, bytes]]:
        """Require at most a request, claim and response in a fixed commit sequence."""
        values = self.tree(tip)
        keys = set(values)
        if keys == {"request.json"}:
            return tip, values
        if keys == {"request.json", "claim.json"}:
            initial = self.parent(tip)
            if self.tree(initial) != {"request.json": values["request.json"]}:
                raise IntegrityError("request was altered")
            return initial, values
        if keys == FILES:
            claim = self.parent(tip)
            if self.tree(claim) != {k: v for k, v in values.items() if k != "response.json"}:
                raise IntegrityError("claim was altered")
            initial = self.parent(claim)
            if self.tree(initial) != {"request.json": values["request.json"]}:
                raise IntegrityError("request was altered")
            return initial, values
        raise IntegrityError("invalid request lifecycle")
