"""Official MCP SDK adapter; endpoints come only from trusted local configuration."""
import asyncio
import os
from contextlib import asynccontextmanager
from urllib.parse import urlparse

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def session(spec):
    if spec.transport == "stdio":
        if not spec.command:
            raise ValueError("missing configured command")
        async with stdio_client(StdioServerParameters(command=spec.command, args=spec.args)) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                yield client
    else:
        url = urlparse(spec.url or "")
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.fragment:
            raise ValueError("configured HTTPS endpoint required")
        headers = {}
        if spec.auth_token_env:
            headers["Authorization"] = "Bearer " + os.environ[spec.auth_token_env]
        async with httpx.AsyncClient(headers=headers, follow_redirects=False, trust_env=False) as http:
            async with streamable_http_client(spec.url, http_client=http) as streams:
                async with ClientSession(streams[0], streams[1]) as client:
                    await client.initialize()
                    yield client


async def execute(spec, request):
    async with asyncio.timeout(request.timeout_seconds):
        async with session(spec) as client:
            if request.operation == "tools/list":
                return (await client.list_tools()).model_dump(mode="json", exclude_none=True)
            result = await client.call_tool(request.tool, request.arguments)
            return result.model_dump(mode="json", exclude_none=True)
