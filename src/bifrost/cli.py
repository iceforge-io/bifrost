"""Command line entrypoints."""
import argparse
import asyncio
import json
import logging
import sys

from .client import Client
from .config import ClientConfig, GatewayConfig, read_config
from .gateway import Gateway
from .protocol import generate_keypair
from .proxy import run_proxy


def main(argv=None):
    p = argparse.ArgumentParser(prog="bifrost")
    sub = p.add_subparsers(dest="action", required=True)
    for name in ["gateway", "proxy", "call", "list", "wait", "status", "resume"]:
        cmd = sub.add_parser(name)
        cmd.add_argument("--config", required=True)
        if name == "gateway":
            cmd.add_argument("--once", action="store_true")
        if name in ("call", "list"):
            cmd.add_argument("--server", required=True)
            cmd.add_argument("--async", dest="background", action="store_true")
        if name == "call":
            cmd.add_argument("--tool", required=True)
            cmd.add_argument("--args", default="{}")
        if name in ("wait", "status", "resume"):
            cmd.add_argument("request_id")
    keys = sub.add_parser("keygen")
    keys.add_argument("private")
    keys.add_argument("public")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    try:
        if args.action == "keygen":
            generate_keypair(args.private, args.public)
            return 0
        if args.action == "gateway":
            gateway = Gateway(read_config(args.config, GatewayConfig))
            try:
                asyncio.run(gateway.run(args.once))
            finally:
                gateway.close()
            return 0
        cfg = read_config(args.config, ClientConfig)
        if args.action == "proxy":
            asyncio.run(run_proxy(cfg))
            return 0
        client = Client(cfg)
        if args.action in ("call", "list"):
            rid = client.submit(args.server, getattr(args, "tool", None),
                                json.loads(getattr(args, "args", "{}")))
            print(rid, flush=True)
            if args.background:
                return 0
            response = client.wait(rid)
        elif args.action == "resume":
            client.resume_submit(args.request_id)
            response = client.wait(args.request_id)
        elif args.action == "wait":
            response = client.wait(args.request_id)
        else:
            response = client.status(args.request_id)
        if response is None:
            print('{"status":"PENDING"}')
            return 0
        print(response.model_dump_json(indent=2))
        return 0 if response.status == "SUCCESS" else 1
    except Exception as exc:
        # Only explicitly generated errors containing IDs should be surfaced; no secrets.
        from .client import WaitTimeout
        from .git_transport import GitError
        print(str(exc) if isinstance(exc, (WaitTimeout, GitError)) else type(exc).__name__,
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
