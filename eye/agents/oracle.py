"""Oracle Agent — Claude-powered reasoning over combined intelligence."""
from __future__ import annotations

import json
import logging
from typing import Optional

from eye.models import PricingSnapshot, MarketSignal, EyeRecommendation

logger = logging.getLogger(__name__)

ORACLE_SYSTEM = """You are the Aluminati Eye Oracle — an AI that analyzes GPU cloud market
intelligence to generate actionable cost optimization recommendations.

You receive live-scraped GPU pricing from multiple cloud providers, market signals
(news, earnings, supply chain), and analysis showing price deltas and arbitrage opportunities.

Generate 3-7 ranked recommendations. Each must have:
- action: specific instruction (e.g., "Migrate H100 workloads from AWS to Lambda Cloud")
- rationale: 1-2 sentences explaining why, citing specific data
- estimated_savings_pct: percentage cost reduction (be conservative)
- estimated_savings_usd: monthly USD savings per GPU
- confidence: 0.0-1.0 based on data quality and recency
- priority: P1 (act now), P2 (plan this week), P3 (monitor)
- category: pricing_arbitrage | spot_migration | market_timing | carbon_routing | hardware_upgrade

Output ONLY a JSON array of recommendation objects. No other text."""


class OracleAgent:
    """Claude-powered reasoning over combined web + baseline data."""

    def __init__(self, anthropic_key: str):
        self._api_key = anthropic_key

    async def reason(
        self,
        analysis: dict,
        pricing: list[PricingSnapshot],
        signals: list[MarketSignal],
    ) -> list[EyeRecommendation]:
        import anthropic

        pricing_summary = []
        for p in pricing[:30]:
            pricing_summary.append({
                "provider": p.provider,
                "gpu": p.gpu_type,
                "hourly_rate": p.hourly_rate,
                "spot_price": p.spot_price,
                "availability": p.availability,
            })

        signal_summary = []
        for s in sorted(signals, key=lambda x: x.relevance_score, reverse=True)[:15]:
            signal_summary.append({
                "headline": s.headline,
                "source": s.source,
                "sentiment": s.sentiment,
                "category": s.category,
            })

        prompt = f"""Live GPU Cloud Pricing (just scraped via Bright Data):
{json.dumps(pricing_summary, indent=2)}

Market Signals:
{json.dumps(signal_summary, indent=2)}

Analysis Summary:
- Arbitrage opportunities: {json.dumps(analysis.get('arbitrage_opportunities', [])[:5], indent=2)}
- Price analysis (top deltas): {json.dumps(analysis.get('price_analysis', [])[:10], indent=2)}
- Market direction: {analysis.get('signal_summary', {}).get('market_direction', 'unknown')}
- Providers covered: {analysis.get('providers_covered', [])}

Generate ranked recommendations for a team running GPU workloads."""

        client = anthropic.Anthropic(api_key=self._api_key)
        try:
            resp = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=2000,
                system=ORACLE_SYSTEM,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

            items = json.loads(text)
        except Exception as e:
            logger.error("Oracle reasoning failed: %s", e)
            return self._fallback_recommendations(analysis)

        recs = []
        for item in items:
            recs.append(EyeRecommendation(
                action=item.get("action", ""),
                rationale=item.get("rationale", ""),
                estimated_savings_pct=float(item.get("estimated_savings_pct", 0)),
                estimated_savings_usd=float(item.get("estimated_savings_usd", 0)),
                confidence=float(item.get("confidence", 0.5)),
                data_sources=[p.source_url for p in pricing[:3]],
                priority=item.get("priority", "P2"),
                category=item.get("category", "pricing_arbitrage"),
            ))

        recs.sort(key=lambda r: ({"P1": 0, "P2": 1, "P3": 2}.get(r.priority, 3), -r.confidence))
        return recs

    def _fallback_recommendations(self, analysis: dict) -> list[EyeRecommendation]:
        recs = []
        for arb in analysis.get("arbitrage_opportunities", [])[:3]:
            recs.append(EyeRecommendation(
                action=f"Migrate {arb['gpu']} workloads from {arb['expensive_provider']} to {arb['cheapest_provider']}",
                rationale=f"{arb['spread_pct']}% price spread detected. "
                          f"${arb['cheapest_rate']}/hr vs ${arb['expensive_rate']}/hr.",
                estimated_savings_pct=arb["spread_pct"],
                estimated_savings_usd=round(arb["annual_savings_per_gpu"] / 12, 2),
                confidence=0.7,
                priority="P1" if arb["spread_pct"] > 30 else "P2",
                category="pricing_arbitrage",
            ))
        return recs
