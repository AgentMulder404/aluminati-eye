export interface PricingSnapshot {
  provider: string;
  gpu_type: string;
  hourly_rate: number;
  spot_price: number | null;
  availability: string;
  region: string;
  source_url: string;
  mcp_tool_used: string;
  scraped_at: number;
}

export interface MarketSignal {
  source: string;
  headline: string;
  url: string;
  summary: string;
  sentiment: number;
  relevance_score: number;
  category: string;
  mcp_tool_used: string;
  scraped_at: number;
}

export interface EyeRecommendation {
  action: string;
  rationale: string;
  estimated_savings_pct: number;
  estimated_savings_usd: number;
  confidence: number;
  data_sources: string[];
  priority: "P1" | "P2" | "P3";
  category: string;
}

export interface MCPCallRecord {
  tool: string;
  arguments: Record<string, unknown>;
  duration_ms: number;
  result_size: number;
  timestamp: number;
  success: boolean;
  error?: string;
}

export interface PriceComparison {
  gpu: string;
  provider: string;
  live_price: number;
  baseline_price: number;
  delta_pct: number;
  savings_monthly_usd: number;
  cheaper: boolean;
}

export interface ArbitrageOpportunity {
  gpu: string;
  cheapest_provider: string;
  cheapest_rate: number;
  expensive_provider: string;
  expensive_rate: number;
  spread_pct: number;
  annual_savings_per_gpu: number;
}

export interface ScanResult {
  pricing: PricingSnapshot[];
  comparisons: PriceComparison[];
  arbitrage: ArbitrageOpportunity[];
  mcp_summary: {
    total_calls: number;
    successful: number;
    failed: number;
    total_duration_ms: number;
    total_data_bytes: number;
    tools_used: string[];
  };
  mcp_call_log: MCPCallRecord[];
}

export interface IntelResult {
  signals: MarketSignal[];
  mcp_summary: {
    total_calls: number;
    total_duration_ms: number;
    tools_used: string[];
  };
  mcp_call_log: MCPCallRecord[];
}

export interface DossierResult {
  pricing: PricingSnapshot[];
  signals: MarketSignal[];
  recommendations: EyeRecommendation[];
  analysis: {
    price_analysis: PriceComparison[];
    arbitrage_opportunities: ArbitrageOpportunity[];
    signal_summary: {
      count: number;
      avg_sentiment: number;
      market_direction: string;
    };
  };
  total_savings_usd: number;
  confidence: number;
  mcp_calls_made: number;
  mcp_call_log: MCPCallRecord[];
}
