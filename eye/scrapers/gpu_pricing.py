"""GPU cloud pricing scraper — uses Bright Data MCP to fetch live pricing."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Optional

from eye.mcp_client import BrightDataMCPClient
from eye.models import PricingSnapshot
from eye.static_rates import BASELINE_GPU_RATES, normalize_gpu_name

logger = logging.getLogger(__name__)

PROVIDER_URLS: dict[str, str] = {
    "runpod": "https://www.runpod.io/pricing",
    "vastai": "https://vast.ai/pricing",
    "lambda": "https://lambdalabs.com/service/gpu-cloud",
    "coreweave": "https://www.coreweave.com/pricing",
    "fluidstack": "https://www.fluidstack.io/pricing",
    "tensordock": "https://www.tensordock.com/pricing",
}


class GPUPricingScraper:
    """Scrapes GPU cloud pricing from multiple providers via Bright Data MCP."""

    def __init__(self, mcp: BrightDataMCPClient, anthropic_key: str = ""):
        self._mcp = mcp
        self._anthropic_key = anthropic_key

    async def scrape_all(
        self,
        providers: Optional[list[str]] = None,
    ) -> list[PricingSnapshot]:
        targets = providers or list(PROVIDER_URLS.keys())
        tasks = [self.scrape_provider(p) for p in targets if p in PROVIDER_URLS]

        discover_task = self._discover_additional_sources()
        all_tasks = tasks + [discover_task]

        results = await asyncio.gather(*all_tasks, return_exceptions=True)
        snapshots: list[PricingSnapshot] = []
        for r in results:
            if isinstance(r, list):
                snapshots.extend(r)
            elif isinstance(r, Exception):
                logger.warning("Scraper error: %s", r)
        return snapshots

    async def scrape_provider(self, provider: str) -> list[PricingSnapshot]:
        url = PROVIDER_URLS.get(provider)
        if not url:
            return []

        logger.info("Scraping %s → %s", provider, url)
        try:
            markdown = await self._mcp.scrape(url)
        except Exception as e:
            logger.error("Failed to scrape %s: %s", provider, e)
            return []

        return await self._parse_pricing(provider, url, markdown)

    async def _discover_additional_sources(self) -> list[PricingSnapshot]:
        try:
            results_text = await self._mcp.discover("GPU cloud rental pricing comparison 2026")
            return await self._parse_discovery_results(results_text)
        except Exception as e:
            logger.warning("Discovery scrape failed: %s", e)
            return []

    async def _parse_pricing(
        self,
        provider: str,
        source_url: str,
        markdown: str,
    ) -> list[PricingSnapshot]:
        if not self._anthropic_key:
            return self._regex_parse(provider, source_url, markdown)

        import anthropic
        client = anthropic.Anthropic(api_key=self._anthropic_key)

        prompt = f"""Extract GPU pricing from this {provider} pricing page.
Return a JSON array where each element has:
- "gpu_type": GPU model name (e.g. "H100 SXM", "A100 80GB", "RTX 4090")
- "hourly_rate": price in USD per hour (number)
- "spot_price": spot/community price if listed, else null
- "availability": "available", "limited", or "sold_out" if indicated
- "region": region if specified, else ""

Only include GPU/accelerator entries. Skip CPU-only instances.
Return ONLY the JSON array, no other text.

Pricing page content:
{markdown[:8000]}"""

        try:
            resp = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            items = json.loads(text)
        except Exception as e:
            logger.warning("Claude parse failed for %s: %s — falling back to regex", provider, e)
            return self._regex_parse(provider, source_url, markdown)

        snapshots = []
        for item in items:
            gpu = normalize_gpu_name(item.get("gpu_type", ""))
            rate = item.get("hourly_rate")
            if not gpu or not rate:
                continue
            snapshots.append(PricingSnapshot(
                provider=provider,
                gpu_type=gpu,
                hourly_rate=float(rate),
                spot_price=float(item["spot_price"]) if item.get("spot_price") else None,
                availability=item.get("availability", "unknown"),
                region=item.get("region", ""),
                source_url=source_url,
                mcp_tool_used="scrape_as_markdown",
            ))
        return snapshots

    def _regex_parse(
        self,
        provider: str,
        source_url: str,
        markdown: str,
    ) -> list[PricingSnapshot]:
        import re
        snapshots = []
        gpu_patterns = [
            r"(H100[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"(A100[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"(RTX\s*4090[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"(L40S?[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"(MI300X?[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"(T4[^|$\n]*?)\s*[\|$]\s*\$?([\d.]+)\s*/\s*hr",
            r"\$?([\d.]+)\s*/\s*hr\s*.*?(H100|A100|RTX\s*4090|L40S?|MI\d+|T4)",
        ]
        for pattern in gpu_patterns:
            for m in re.finditer(pattern, markdown, re.IGNORECASE):
                groups = m.groups()
                if len(groups) == 2:
                    try:
                        float(groups[1])
                        gpu_name, price = groups[0], groups[1]
                    except ValueError:
                        gpu_name, price = groups[1], groups[0]
                    gpu = normalize_gpu_name(gpu_name)
                    snapshots.append(PricingSnapshot(
                        provider=provider,
                        gpu_type=gpu,
                        hourly_rate=float(price),
                        source_url=source_url,
                        mcp_tool_used="scrape_as_markdown",
                    ))
        return snapshots

    async def _parse_discovery_results(self, text: str) -> list[PricingSnapshot]:
        return []

    def compare_to_baseline(
        self,
        live: list[PricingSnapshot],
    ) -> list[dict]:
        comparisons = []
        for snap in live:
            baseline = BASELINE_GPU_RATES.get(snap.gpu_type)
            if baseline is None:
                continue
            delta_pct = round((1.0 - snap.hourly_rate / baseline) * 100, 1) if baseline > 0 else 0.0
            savings_monthly = round((baseline - snap.hourly_rate) * 730, 2)
            comparisons.append({
                "gpu": snap.gpu_type,
                "provider": snap.provider,
                "live_price": snap.hourly_rate,
                "baseline_price": baseline,
                "delta_pct": delta_pct,
                "savings_monthly_usd": savings_monthly,
                "cheaper": snap.hourly_rate < baseline,
            })
        comparisons.sort(key=lambda x: x["delta_pct"], reverse=True)
        return comparisons
