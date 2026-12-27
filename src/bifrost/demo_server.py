"""Synthetic local MCP server for contract tests."""
import asyncio

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server

server = Server("bifrost-synthetic-demo")


@server.list_tools()
async def list_tools():
    return [types.Tool(name="echo", description="Echo a synthetic test string",
                       inputSchema={"type": "object", "properties": {
                           "text": {"type": "string", "maxLength": 256}},
                           "required": ["text"], "additionalProperties": False})]


@server.call_tool()
async def call_tool(name, arguments):
    if name != "echo":
        raise ValueError("unknown tool")
    return [types.TextContent(type="text", text=arguments["text"])]


async def run():
    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(run())
