"""Set up a local, synthetic-only demonstration. Never use real credentials."""
import argparse
import subprocess
from pathlib import Path

import yaml
from bifrost.protocol import generate_keypair


def main():
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    args = p.parse_args()
    root = args.directory.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    remote = root / "requests.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True)
    base = root / "base"
    subprocess.run(["git", "init", "-b", "main", str(base)], check=True)
    subprocess.run(["git", "-C", str(base), "-c", "user.name=Bifrost Demo", "-c",
                    "user.email=demo@localhost", "commit", "--allow-empty", "-m", "bootstrap"],
                   check=True)
    subprocess.run(["git", "-C", str(base), "push", str(remote), "main"], check=True)
    for role in ("client", "gateway"):
        generate_keypair(str(root / (role + ".pem")), str(root / (role + ".pub")))
    tool = {
        "server": "demo", "name": "echo", "description": "Echo synthetic text",
        "input_schema": {"type": "object", "properties": {
            "text": {"type": "string", "maxLength": 256}},
            "required": ["text"], "additionalProperties": False},
        "result_schema": {"type": "object", "properties": {
            "content": {"type": "array", "maxItems": 1, "items": {
                "type": "object", "properties": {
                    "type": {"const": "text"}, "text": {"type": "string", "maxLength": 256}},
                "required": ["type", "text"], "additionalProperties": False}},
            "isError": {"type": "boolean"}},
            "required": ["content"], "additionalProperties": False}
    }
    configs = {
        "client": {
            "git": {"remote": str(remote), "cache": str(root / "client.git")},
            "client_id": "demo-client", "private_key": str(root / "client.pem"),
            "gateway_public_key": str(root / "gateway.pub"), "state_dir": str(root / "client-state"),
            "catalog": [tool]
        },
        "gateway": {
            "git": {"remote": str(remote), "cache": str(root / "gateway.git")},
            "gateway_id": "demo-gateway", "private_key": str(root / "gateway.pem"),
            "clients": {"demo-client": str(root / "client.pub")}, "ledger": str(root / "ledger.db"),
            "servers": {"demo": {"transport": "stdio", "command": "python",
                                 "args": ["-m", "bifrost.demo_server"]}},
            "tools": [tool], "grants": {"demo-client": ["demo/echo"]}
        }
    }
    for role, cfg in configs.items():
        (root / (role + ".yaml")).write_text(yaml.safe_dump(cfg))
    print(f"Demo files: {root}")


if __name__ == "__main__":
    main()
