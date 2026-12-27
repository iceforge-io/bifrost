"""Local stdio MCP adapter exposing only its configured approved catalog."""
import asyncio

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from .client import Client, WaitTimeout
from .config import ClientConfig


async def run_proxy(cfg: ClientConfig):
    client = Client(cfg)
    server = Server("bifrost")
    tools = {}
    for spec in cfg.catalog:
        name = spec.server.replace("-", "_") + "__" + spec.name.replace("-", "_")
        if name in tools:
            raise ValueError("tool namespace collision")
        tools[name] = spec
    lock = asyncio.Lock()

    @server.list_tools()
    async def list_tools():
        return [types.Tool(name=name, description=spec.description,
                           inputSchema=spec.input_schema)
                for name, spec in tools.items()]

    @server.call_tool()
    async def call_tool(name, arguments):
        spec = tools.get(name)
        if spec is None:
            raise ValueError("tool not approved in local catalog")
        # A single client cache safely serializes submissions; wait happens off event loop.
        async with lock:
            rid = await asyncio.to_thread(client.submit, spec.server, spec.name, arguments)
            try:
                result = await asyncio.to_thread(client.wait, rid)
            except WaitTimeout:
                return types.CallToolResult(
                    content=[types.TextContent(type="text", text=f"Pending request {rid}; use bifrost wait")],
                    isError=True)
        if result.status != "SUCCESS":
            return types.CallToolResult(
                content=[types.TextContent(type="text", text=f"{rid}: {result.status}")],
                isError=True)
        return types.CallToolResult.model_validate(result.result)

    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())
