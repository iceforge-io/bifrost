"""Fail-closed tool policy with fixed aliases and local schemas."""
import jsonschema

from .config import GatewayConfig
from .protocol import canonical, RESPONSE_LIMIT


class Denied(ValueError):
    pass


class Policy:
    def __init__(self, cfg: GatewayConfig):
        self.cfg = cfg
        self.tools = {}
        if cfg.mode == "authorized" and not cfg.approval_reference:
            raise Denied("authorization reference required")
        for tool in cfg.tools:
            ident = f"{tool.server}/{tool.name}"
            if ident in self.tools or tool.server not in cfg.servers:
                raise Denied("invalid tool policy")
            jsonschema.Draft202012Validator.check_schema(tool.input_schema)
            jsonschema.Draft202012Validator.check_schema(tool.result_schema)
            self.tools[ident] = tool
        if cfg.mode == "synthetic":
            for server in cfg.servers.values():
                if server.transport != "stdio" or server.command not in ("python", "python3"):
                    raise Denied("synthetic mode only allows the demo process")
                if server.args != ["-m", "bifrost.demo_server"]:
                    raise Denied("synthetic mode only allows the demo module")

    def available(self, request):
        allowed = self.cfg.grants.get(request.client_id, [])
        return [t for key, t in self.tools.items()
                if key in allowed and t.server == request.server]

    def authorize(self, request):
        candidates = self.available(request)
        if not candidates:
            raise Denied("server not authorized")
        if request.operation == "tools/list":
            return candidates
        for tool in candidates:
            if tool.name == request.tool:
                try:
                    jsonschema.validate(request.arguments, tool.input_schema)
                except jsonschema.ValidationError as exc:
                    raise Denied("arguments rejected") from exc
                return tool
        raise Denied("tool not authorized")

    def filter_result(self, result, tool):
        # MVP does not relay binary/resource content or arbitrary metadata.
        if set(result) - {"content", "structuredContent", "isError"}:
            raise Denied("unsupported result fields")
        if result.get("isError"):
            return {"content": [{"type": "text", "text": "Upstream tool reported an error"}],
                    "isError": True}
        for item in result.get("content", []):
            if not isinstance(item, dict) or set(item) != {"type", "text"} or item["type"] != "text":
                raise Denied("unsupported content")
        if len(canonical(result)) > RESPONSE_LIMIT // 2:
            raise Denied("response too large")
        try:
            jsonschema.validate(result, tool.result_schema)
        except jsonschema.ValidationError as exc:
            raise Denied("result rejected") from exc
        return result
