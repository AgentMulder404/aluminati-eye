"""Bright Data MCP client — STDIO transport wrapper.

Connects to the Bright Data MCP Server via `npx @brightdata/mcp` and
exposes search, scrape, and discover tools. Every call is logged with
timing for hackathon demo visibility.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any, Optional

from eye.config import get_config
from eye.models import MCPCallRecord

logger = logging.getLogger(__name__)


class BrightDataMCPClient:
    """Manages connection to Bright Data MCP Server via STDIO transport."""

    def __init__(
        self,
        api_token: Optional[str] = None,
        web_unlocker_zone: Optional[str] = None,
        pro_mode: bool = True,
    ):
        cfg = get_config()
        self._api_token = api_token or cfg["brightdata_api_token"]
        self._zone = web_unlocker_zone or cfg["brightdata_web_unlocker_zone"]
        self._pro_mode = pro_mode
        self._session: Any = None
        self._client: Any = None
        self._tools: dict[str, Any] = {}
        self._call_log: list[MCPCallRecord] = []
        self._connected = False

    async def connect(self) -> None:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        env = {
            "API_TOKEN": self._api_token,
            "WEB_UNLOCKER_ZONE": self._zone,
        }
        if self._pro_mode:
            env["PRO_MODE"] = "true"

        server_params = StdioServerParameters(
            command="npx",
            args=["@brightdata/mcp"],
            env={**os.environ, **env},
        )

        self._transport = stdio_client(server_params)
        self._streams = await self._transport.__aenter__()
        read_stream, write_stream = self._streams
        self._session = ClientSession(read_stream, write_stream)
        await self._session.__aenter__()
        await self._session.initialize()

        tools_result = await self._session.list_tools()
        self._tools = {t.name: t for t in tools_result.tools}
        self._connected = True
        logger.info("Connected to Bright Data MCP — %d tools available", len(self._tools))

    async def disconnect(self) -> None:
        if self._session:
            await self._session.__aexit__(None, None, None)
        if self._transport:
            await self._transport.__aexit__(None, None, None)
        self._connected = False

    async def call_tool(self, tool_name: str, arguments: dict) -> Any:
        if not self._connected:
            raise RuntimeError("Not connected — call connect() first")

        t0 = time.time()
        record = MCPCallRecord(
            tool=tool_name,
            arguments=arguments,
            duration_ms=0,
            result_size=0,
            timestamp=t0,
            success=False,
        )

        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                result = await self._session.call_tool(tool_name, arguments)
                elapsed = (time.time() - t0) * 1000
                content_text = ""
                if result.content:
                    content_text = result.content[0].text if hasattr(result.content[0], "text") else str(result.content[0])
                record.duration_ms = round(elapsed, 1)
                record.result_size = len(content_text)
                record.success = True
                self._call_log.append(record)
                logger.info(
                    "MCP %s → %d bytes in %.0fms",
                    tool_name, record.result_size, elapsed,
                )
                return content_text
            except Exception as e:
                last_err = e
                wait = 2 ** (attempt + 1)
                logger.warning("MCP %s attempt %d failed: %s — retrying in %ds", tool_name, attempt + 1, e, wait)
                await asyncio.sleep(wait)

        record.duration_ms = round((time.time() - t0) * 1000, 1)
        record.error = str(last_err)
        self._call_log.append(record)
        raise RuntimeError(f"MCP {tool_name} failed after 3 attempts: {last_err}")

    async def search(self, query: str) -> str:
        return await self.call_tool("search_engine", {"query": query})

    async def scrape(self, url: str) -> str:
        return await self.call_tool("scrape_as_markdown", {"url": url})

    async def discover(self, query: str) -> str:
        return await self.call_tool("discover", {"query": query})

    def get_call_log(self) -> list[MCPCallRecord]:
        return list(self._call_log)

    def get_call_summary(self) -> dict:
        total = len(self._call_log)
        success = sum(1 for c in self._call_log if c.success)
        total_ms = sum(c.duration_ms for c in self._call_log)
        total_bytes = sum(c.result_size for c in self._call_log)
        return {
            "total_calls": total,
            "successful": success,
            "failed": total - success,
            "total_duration_ms": round(total_ms, 1),
            "total_data_bytes": total_bytes,
            "tools_used": list({c.tool for c in self._call_log}),
        }

    @property
    def available_tools(self) -> list[str]:
        return list(self._tools.keys())

    @property
    def connected(self) -> bool:
        return self._connected
