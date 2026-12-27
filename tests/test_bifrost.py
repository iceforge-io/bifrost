import asyncio
import subprocess
import tempfile
import unittest
from pathlib import Path

from bifrost.client import Client, WaitTimeout
from bifrost.config import ClientConfig, GatewayConfig
from bifrost.gateway import Gateway
from bifrost.git_transport import GitError
from bifrost.protocol import generate_keypair


TOOL = {
    "server": "demo", "name": "echo", "description": "Echo synthetic text",
    "input_schema": {"type": "object", "properties": {"text": {"type": "string", "maxLength": 256}},
                     "required": ["text"], "additionalProperties": False},
    "result_schema": {"type": "object", "properties": {
        "content": {"type": "array", "maxItems": 1, "items": {"type": "object", "properties": {
            "type": {"const": "text"}, "text": {"type": "string", "maxLength": 256}},
            "required": ["type", "text"], "additionalProperties": False}},
        "isError": {"type": "boolean"}}, "required": ["content"], "additionalProperties": False}
}


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        work = self.root / "base"
        subprocess.run(["git", "init", "-b", "main", str(work)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(work), "-c", "user.name=Test", "-c",
                        "user.email=test@localhost", "commit", "--allow-empty", "-m", "base"],
                       check=True, capture_output=True)
        subprocess.run(["git", "-C", str(work), "push", str(remote), "main"],
                       check=True, capture_output=True)
        for name in ("client", "gateway"):
            generate_keypair(str(self.root / (name + ".pem")), str(self.root / (name + ".pub")))
        self.client_cfg = ClientConfig.model_validate({
            "git": {"remote": str(remote), "cache": str(self.root / "client.git")},
            "client_id": "tester", "private_key": str(self.root / "client.pem"),
            "gateway_public_key": str(self.root / "gateway.pub"),
            "state_dir": str(self.root / "client-state"), "poll_interval": 0.02,
            "wait_timeout": 0.1, "catalog": [TOOL]})
        self.gateway_cfg = GatewayConfig.model_validate({
            "git": {"remote": str(remote), "cache": str(self.root / "gateway.git")},
            "gateway_id": "gateway", "private_key": str(self.root / "gateway.pem"),
            "clients": {"tester": str(self.root / "client.pub")},
            "ledger": str(self.root / "ledger.db"), "poll_interval": 0.02,
            "servers": {"demo": {"transport": "stdio", "command": "python",
                                 "args": ["-m", "bifrost.demo_server"]}},
            "tools": [TOOL], "grants": {"tester": ["demo/echo"]}})
        self.client = Client(self.client_cfg)

    def gateway(self, executor=None):
        return Gateway(self.gateway_cfg, **({"executor": executor} if executor else {}))

    def scan(self, gateway):
        asyncio.run(gateway.scan())

    def test_real_mcp_round_trip(self):
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        request_sha = self.client.git.head(rid)
        gateway = self.gateway()
        try:
            self.scan(gateway)
            result = self.client.wait(rid)
            self.assertEqual(result.status, "SUCCESS")
            self.assertEqual(result.result["content"][0]["text"], "synthetic")
            self.assertEqual(result.request_commit_sha, request_sha)
            self.assertEqual(gateway.ledger.get(rid)["state"], "PUBLISHED")
            self.assertEqual(self.client.git.inspect(self.client.git.head(rid))[0], request_sha)
        finally:
            gateway.close()

    def test_denied_and_expired(self):
        rid = self.client.submit("demo", "unknown", {})
        expired = self.client.submit("demo", "echo", {"text": "synthetic"}, lifetime=0.001)
        calls = []
        async def fake(*args):
            calls.append(args)
        gateway = self.gateway(fake)
        try:
            self.scan(gateway)
            self.assertEqual(self.client.wait(rid).status, "REJECTED")
            self.assertEqual(self.client.wait(expired).status, "EXPIRED")
            self.assertFalse(calls)
        finally:
            gateway.close()

    def test_client_resume(self):
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        with self.assertRaises(WaitTimeout):
            self.client.wait(rid)
        gateway = self.gateway()
        try:
            self.scan(gateway)
            restarted = Client(self.client_cfg)
            self.assertEqual(restarted.wait(rid).status, "SUCCESS")
        finally:
            gateway.close()

    def test_publication_retry_never_reexecutes(self):
        calls = []
        async def fake(spec, request):
            calls.append(request.request_id)
            return {"content": [{"type": "text", "text": "synthetic"}], "isError": False}
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        gateway = self.gateway(fake)
        original = gateway.git.push
        def fail_response(request_id, sha):
            if "response.json" in gateway.git.tree(sha):
                raise GitError("injected outage")
            original(request_id, sha)
        gateway.git.push = fail_response
        try:
            self.scan(gateway)
            self.assertEqual(gateway.ledger.get(rid)["state"], "STORED")
        finally:
            gateway.close()
        gateway = self.gateway(fake)
        try:
            self.scan(gateway)
            self.assertEqual(self.client.wait(rid).status, "SUCCESS")
            self.assertEqual(calls, [rid])
        finally:
            gateway.close()

    def test_ambiguous_execution_is_not_replayed(self):
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        class Crash(BaseException):
            pass
        async def crash(*args):
            raise Crash()
        gateway = self.gateway(crash)
        try:
            with self.assertRaises(Crash):
                self.scan(gateway)
            self.assertEqual(gateway.ledger.get(rid)["state"], "EXECUTING")
        finally:
            gateway.close()
        calls = []
        async def fake(*args):
            calls.append(args)
        gateway = self.gateway(fake)
        try:
            self.scan(gateway)
            self.assertEqual(self.client.wait(rid).status, "UNCERTAIN")
            self.assertFalse(calls)
        finally:
            gateway.close()

    def test_signed_catalog(self):
        rid = self.client.submit("demo")
        gateway = self.gateway()
        try:
            self.scan(gateway)
            self.assertEqual(self.client.wait(rid).result["tools"][0]["name"], "echo")
        finally:
            gateway.close()

    def test_tampering_rejected(self):
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        tip = self.client.git.head(rid)
        raw = self.client.git.tree(tip)["request.json"].replace(b"synthetic", b"tampered!")
        sha = self.client.git.commit(tip, {"request.json": raw}, "tamper")
        self.client.git.push(rid, sha)
        calls = []
        async def fake(*args):
            calls.append(args)
        gateway = self.gateway(fake)
        try:
            self.scan(gateway)
            self.assertIsNone(gateway.ledger.get(rid))
            self.assertFalse(calls)
            with self.assertRaises(ValueError):
                self.client.status(rid)
        finally:
            gateway.close()

    def test_real_stdio_proxy(self):
        import yaml
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        config = self.root / "client.yaml"
        config.write_text(yaml.safe_dump(self.client_cfg.model_dump(mode="json")))
        proxy_cfg = self.client_cfg.model_copy(update={"wait_timeout": 10})
        config.write_text(yaml.safe_dump(proxy_cfg.model_dump(mode="json")))

        async def scenario():
            gateway = self.gateway()
            daemon = asyncio.create_task(gateway.run())
            try:
                async with stdio_client(StdioServerParameters(
                        command="python", args=["-m", "bifrost.cli", "proxy", "--config", str(config)]
                )) as streams:
                    async with ClientSession(*streams) as session:
                        await session.initialize()
                        catalog = await session.list_tools()
                        self.assertEqual(catalog.tools[0].name, "demo__echo")
                        result = await session.call_tool("demo__echo", {"text": "through proxy"})
                        self.assertFalse(result.isError)
                        self.assertEqual(result.content[0].text, "through proxy")
            finally:
                daemon.cancel()
                await asyncio.gather(daemon, return_exceptions=True)
                gateway.close()

        asyncio.run(scenario())

    def test_claim_race(self):
        rid = self.client.submit("demo", "echo", {"text": "synthetic"})
        tip = self.client.git.head(rid)
        files = self.client.git.tree(tip)
        one = self.client.git.commit(tip, {**files, "claim.json": b"one"}, "one")
        two = self.client.git.commit(tip, {**files, "claim.json": b"two"}, "two")
        self.client.git.push(rid, one)
        with self.assertRaises(GitError):
            self.client.git.push(rid, two)


if __name__ == "__main__":
    unittest.main()
