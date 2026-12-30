import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from . import config
from .policy import SCHEMAS


def local_client(headers=None, timeout=None, auth=None):
    return httpx.AsyncClient(
        headers=headers,
        timeout=timeout,
        auth=auth,
        trust_env=False,
        follow_redirects=True,
    )


async def discover():
    async with streamablehttp_client(
        config.MCP_URL,
        timeout=8,
        sse_read_timeout=12,
        httpx_client_factory=local_client,
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            response = await session.list_tools()
            tools = []
            for tool in response.tools:
                if tool.name not in SCHEMAS:
                    continue
                # Discover live MCP names and descriptions. Remove transport-only fields.
                schema = tool.inputSchema
                props = {
                    k: v
                    for k, v in schema.get("properties", {}).items()
                    if k not in ("request_id", "capability")
                }
                # Gemini supports this subset. Pydantic remains authoritative after selection.
                props = {
                    k: {
                        kk: vv
                        for kk, vv in v.items()
                        if kk in ("type", "enum", "description")
                    }
                    for k, v in props.items()
                }
                required = [k for k in schema.get("required", []) if k in props]
                tools.append(
                    {
                        "name": tool.name,
                        "description": tool.description or tool.name,
                        "parameters": {
                            "type": "object",
                            "properties": props,
                            "required": required,
                        },
                    }
                )
            return tools


async def invoke(record):
    async with streamablehttp_client(
        config.MCP_URL,
        timeout=8,
        sse_read_timeout=12,
        httpx_client_factory=local_client,
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            response = await session.call_tool(
                record["tool"],
                arguments={
                    **record["args"],
                    "request_id": record["id"],
                    "capability": config.MCP_TOKEN,
                },
            )
            if response.isError:
                raise RuntimeError("MCP tool returned an error.")
            # Current FastMCP dict outputs include structuredContent.
            if response.structuredContent is not None:
                return response.structuredContent
            import json

            return json.loads(response.content[0].text)
