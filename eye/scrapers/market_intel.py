"""Market intelligence scraper — SERP search for GPU market signals."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Optional

from eye.mcp_client import BrightDataMCPClient
from eye.models import MarketSignal

logger = logging.getLogger(__name__)

DEFAULT_QUERIES = [
    "NVIDIA GPU cloud pricing changes 2026",
    "AMD MI300X availability supply chain update",
    "GPU spot pricing trends AI infrastructure cost",
    "NVIDIA earnings datacenter GPU revenue quarterly",
    "GPU cloud provider comparison runpod lambda coreweave",
    "AI infrastructure cost reduction strategies",
    "regional electricity rates data center pricing",
]


class MarketIntelScraper:
    """Searches for GPU market intelligence via Bright Data MCP."""

    def __init__(self, mcp: BrightDataMCPClient, anthropic_key: str = ""):
        self._mcp = mcp
        self._anthropic_key = anthropic_key

    async def scan(
        self,
        queries: Optional[list[str]] = None,
        max_per_query: int = 5,
    ) -> list[MarketSignal]:
        targets = queries or DEFAULT_QUERIES
        tasks = [self._search_query(q) for q in targets]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        signals: list[MarketSignal] = []
        for r in results:
            if isinstance(r, list):
                signals.extend(r)
            elif isinstance(r, Exception):
                logger.warning("Search error: %s", r)

        seen_urls: set[str] = set()
        deduped: list[MarketSignal] = []
        for s in signals:
            if s.url not in seen_urls:
                seen_urls.add(s.url)
                deduped.append(s)

        if self._anthropic_key and deduped:
            deduped = await self._analyze_sentiment(deduped)

        deduped.sort(key=lambda s: s.relevance_score, reverse=True)
        return deduped

    async def _search_query(self, query: str) -> list[MarketSignal]:
        logger.info("Searching: %s", query)
        try:
            result_text = await self._mcp.search(query)
        except Exception as e:
            logger.error("Search failed for '%s': %s", query, e)
            return []

        return self._parse_search_results(result_text, query)

    def _parse_search_results(self, text: str, query: str) -> list[MarketSignal]:
        signals = []
        try:
            data = json.loads(text)
            items = data if isinstance(data, list) else data.get("results", data.get("organic", []))
            for item in items:
                signals.append(MarketSignal(
                    source=item.get("source", item.get("domain", "web")),
                    headline=item.get("title", ""),
                    url=item.get("url", item.get("link", "")),
                    summary=item.get("snippet", item.get("description", "")),
                    relevance_score=0.5,
                    category=self._classify_category(item.get("title", "") + " " + item.get("snippet", "")),
                    mcp_tool_used="search_engine",
                ))
        except (json.JSONDecodeError, TypeError):
            lines = text.strip().split("\n")
            for line in lines:
                line = line.strip("- *")
                if len(line) > 20:
                    signals.append(MarketSignal(
                        source="web",
                        headline=line[:200],
                        url="",
                        summary="",
                        relevance_score=0.3,
                        category="general",
                        mcp_tool_used="search_engine",
                    ))
        return signals

    def _classify_category(self, text: str) -> str:
        text_lower = text.lower()
        if any(w in text_lower for w in ["price", "cost", "pricing", "rate", "discount"]):
            return "pricing"
        if any(w in text_lower for w in ["supply", "shortage", "availability", "chip", "manufacture"]):
            return "supply_chain"
        if any(w in text_lower for w in ["earnings", "revenue", "quarterly", "fiscal", "profit"]):
            return "earnings"
        if any(w in text_lower for w in ["regulation", "policy", "government", "tariff", "export"]):
            return "policy"
        return "general"

    async def _analyze_sentiment(self, signals: list[MarketSignal]) -> list[MarketSignal]:
        import anthropic
        client = anthropic.Anthropic(api_key=self._anthropic_key)

        batch = [{"headline": s.headline, "summary": s.summary} for s in signals[:20]]
        prompt = f"""Analyze sentiment and relevance of these GPU market signals.
Return a JSON array with one object per signal:
- "index": 0-based index
- "sentiment": float from -1.0 (very bearish for GPU costs) to 1.0 (very bullish/costs rising)
- "relevance": float from 0.0 (irrelevant) to 1.0 (highly relevant to GPU infrastructure decisions)

Signals:
{json.dumps(batch, indent=2)}

Return ONLY the JSON array."""

        try:
            resp = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1500,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            scored = json.loads(text)
            for item in scored:
                idx = item.get("index", -1)
                if 0 <= idx < len(signals):
                    signals[idx].sentiment = float(item.get("sentiment", 0))
                    signals[idx].relevance_score = float(item.get("relevance", 0.5))
        except Exception as e:
            logger.warning("Sentiment analysis failed: %s", e)

        return signals

    async def deep_scrape(self, signal: MarketSignal) -> MarketSignal:
        if not signal.url:
            return signal
        try:
            content = await self._mcp.scrape(signal.url)
            signal.summary = content[:2000]
            signal.mcp_tool_used = "scrape_as_markdown"
        except Exception as e:
            logger.warning("Deep scrape failed for %s: %s", signal.url, e)
        return signal
