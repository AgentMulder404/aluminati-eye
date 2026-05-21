"""Analyzer Agent — combines web data with baseline GPU knowledge."""
from __future__ import annotations

import logging
from collections import defaultdict

from eye.models import PricingSnapshot, MarketSignal
from eye.static_rates import BASELINE_GPU_RATES, GPU_SPECS, HOURS_PER_MONTH

logger = logging.getLogger(__name__)


class AnalyzerAgent:
    """Combines live web pricing with static baseline data to find opportunities."""

    def analyze(
        self,
        pricing: list[PricingSnapshot],
        signals: list[MarketSignal],
    ) -> dict:
        price_analysis = self._analyze_pricing(pricing)
        arbitrage = self._find_arbitrage(pricing)
        signal_summary = self._summarize_signals(signals)

        return {
            "price_analysis": price_analysis,
            "arbitrage_opportunities": arbitrage,
            "signal_summary": signal_summary,
            "gpu_count_scraped": len(pricing),
            "signal_count": len(signals),
            "providers_covered": list({p.provider for p in pricing}),
        }

    def _analyze_pricing(self, pricing: list[PricingSnapshot]) -> list[dict]:
        results = []
        for snap in pricing:
            baseline = BASELINE_GPU_RATES.get(snap.gpu_type)
            if baseline is None:
                continue

            delta = baseline - snap.hourly_rate
            delta_pct = (delta / baseline * 100) if baseline > 0 else 0
            monthly_savings = delta * HOURS_PER_MONTH

            results.append({
                "gpu": snap.gpu_type,
                "provider": snap.provider,
                "live_rate": snap.hourly_rate,
                "baseline_rate": baseline,
                "delta_usd": round(delta, 4),
                "delta_pct": round(delta_pct, 1),
                "monthly_savings": round(monthly_savings, 2),
                "spot_available": snap.spot_price is not None,
                "spot_price": snap.spot_price,
                "availability": snap.availability,
            })

        results.sort(key=lambda x: x["delta_pct"], reverse=True)
        return results

    def _find_arbitrage(self, pricing: list[PricingSnapshot]) -> list[dict]:
        by_gpu: dict[str, list[PricingSnapshot]] = defaultdict(list)
        for snap in pricing:
            by_gpu[snap.gpu_type].append(snap)

        opportunities = []
        for gpu, snaps in by_gpu.items():
            if len(snaps) < 2:
                continue
            snaps_sorted = sorted(snaps, key=lambda s: s.hourly_rate)
            cheapest = snaps_sorted[0]
            most_expensive = snaps_sorted[-1]

            if most_expensive.hourly_rate <= 0:
                continue

            spread_pct = round(
                (1 - cheapest.hourly_rate / most_expensive.hourly_rate) * 100, 1
            )
            if spread_pct < 5:
                continue

            opportunities.append({
                "gpu": gpu,
                "cheapest_provider": cheapest.provider,
                "cheapest_rate": cheapest.hourly_rate,
                "expensive_provider": most_expensive.provider,
                "expensive_rate": most_expensive.hourly_rate,
                "spread_pct": spread_pct,
                "annual_savings_per_gpu": round(
                    (most_expensive.hourly_rate - cheapest.hourly_rate) * HOURS_PER_MONTH * 12, 2
                ),
            })

        opportunities.sort(key=lambda x: x["spread_pct"], reverse=True)
        return opportunities

    def _summarize_signals(self, signals: list[MarketSignal]) -> dict:
        if not signals:
            return {"count": 0, "avg_sentiment": 0, "categories": {}}

        by_cat: dict[str, list[MarketSignal]] = defaultdict(list)
        for s in signals:
            by_cat[s.category].append(s)

        avg_sentiment = sum(s.sentiment for s in signals) / len(signals)
        top_signals = sorted(signals, key=lambda s: s.relevance_score, reverse=True)[:5]

        return {
            "count": len(signals),
            "avg_sentiment": round(avg_sentiment, 3),
            "categories": {cat: len(sigs) for cat, sigs in by_cat.items()},
            "top_signals": [
                {"headline": s.headline, "sentiment": s.sentiment, "relevance": s.relevance_score}
                for s in top_signals
            ],
            "market_direction": "bearish" if avg_sentiment < -0.2 else "bullish" if avg_sentiment > 0.2 else "neutral",
        }
