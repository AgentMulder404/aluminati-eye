"""Watcher Agent — orchestrates all web scrapers."""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from eye.mcp_client import BrightDataMCPClient
from eye.models import PricingSnapshot, MarketSignal
from eye.scrapers.gpu_pricing import GPUPricingScraper
from eye.scrapers.market_intel import MarketIntelScraper

logger = logging.getLogger(__name__)


class WatcherAgent:
    """Orchestrates Bright Data MCP scrapers to collect web intelligence."""

    def __init__(self, mcp: BrightDataMCPClient, anthropic_key: str = ""):
        self._mcp = mcp
        self._pricing = GPUPricingScraper(mcp, anthropic_key)
        self._intel = MarketIntelScraper(mcp, anthropic_key)

    async def full_scan(
        self,
        providers: Optional[list[str]] = None,
        queries: Optional[list[str]] = None,
    ) -> tuple[list[PricingSnapshot], list[MarketSignal]]:
        logger.info("Watcher: starting full scan")
        pricing_task = self._pricing.scrape_all(providers)
        intel_task = self._intel.scan(queries)

        pricing, signals = await asyncio.gather(pricing_task, intel_task)
        logger.info(
            "Watcher: scan complete — %d pricing snapshots, %d market signals",
            len(pricing), len(signals),
        )
        return pricing, signals

    async def pricing_only(
        self,
        providers: Optional[list[str]] = None,
    ) -> list[PricingSnapshot]:
        return await self._pricing.scrape_all(providers)

    async def intel_only(
        self,
        queries: Optional[list[str]] = None,
    ) -> list[MarketSignal]:
        return await self._intel.scan(queries)

    def compare_pricing(self, snapshots: list[PricingSnapshot]) -> list[dict]:
        return self._pricing.compare_to_baseline(snapshots)
