"""Data models for Aluminati Eye intelligence pipeline."""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class PricingSnapshot:
    provider: str
    gpu_type: str
    hourly_rate: float
    spot_price: Optional[float] = None
    availability: str = "unknown"
    region: str = ""
    instance_type: str = ""
    source_url: str = ""
    mcp_tool_used: str = ""
    scraped_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MarketSignal:
    source: str
    headline: str
    url: str = ""
    summary: str = ""
    sentiment: float = 0.0
    relevance_score: float = 0.0
    category: str = "general"
    mcp_tool_used: str = ""
    scraped_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class EyeRecommendation:
    action: str
    rationale: str
    estimated_savings_pct: float = 0.0
    estimated_savings_usd: float = 0.0
    confidence: float = 0.0
    data_sources: list[str] = field(default_factory=list)
    priority: str = "P2"
    category: str = "pricing_arbitrage"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MCPCallRecord:
    tool: str
    arguments: dict
    duration_ms: float
    result_size: int
    timestamp: float
    success: bool
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class IntelDossier:
    generated_at: float = field(default_factory=time.time)
    pricing_data: list[PricingSnapshot] = field(default_factory=list)
    market_signals: list[MarketSignal] = field(default_factory=list)
    recommendations: list[EyeRecommendation] = field(default_factory=list)
    total_estimated_savings_usd: float = 0.0
    confidence_score: float = 0.0
    mcp_calls_made: int = 0
    mcp_call_log: list[MCPCallRecord] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "pricing_data": [p.to_dict() for p in self.pricing_data],
            "market_signals": [s.to_dict() for s in self.market_signals],
            "recommendations": [r.to_dict() for r in self.recommendations],
            "total_estimated_savings_usd": self.total_estimated_savings_usd,
            "confidence_score": self.confidence_score,
            "mcp_calls_made": self.mcp_calls_made,
            "mcp_call_log": [c.to_dict() for c in self.mcp_call_log],
        }
