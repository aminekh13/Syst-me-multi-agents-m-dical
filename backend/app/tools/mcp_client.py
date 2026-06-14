"""
mcp_client.py – MCP client integration.
Loads tools exposed by the local MCP server and makes them available
as LangChain-compatible tools.
"""
import asyncio
import logging
from typing import Optional
from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)

# MCP server URL (running locally via mcp_server/server.py)
MCP_SERVER_URL = "http://localhost:8001/sse"


async def load_mcp_tools() -> list[BaseTool]:
    """
    Connect to the MCP server and load all available tools as LangChain tools.
    Falls back to an empty list if the MCP server is not available.
    """
    try:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        async with MultiServerMCPClient(
            {
                "medical_mcp": {
                    "url": MCP_SERVER_URL,
                    "transport": "sse",
                }
            }
        ) as client:
            tools = client.get_tools()
            logger.info(f"Loaded {len(tools)} tool(s) from MCP server.")
            return tools
    except Exception as exc:
        logger.warning(
            f"MCP server not reachable ({exc}). "
            "Proceeding without MCP tools."
        )
        return []


def get_mcp_tools_sync() -> list[BaseTool]:
    """Synchronous wrapper for use in non-async contexts."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Already inside an event loop — schedule as a task
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, load_mcp_tools())
                return future.result(timeout=10)
        else:
            return loop.run_until_complete(load_mcp_tools())
    except Exception as exc:
        logger.warning(f"Could not load MCP tools synchronously: {exc}")
        return []
