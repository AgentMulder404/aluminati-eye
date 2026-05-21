"use client";

import { useState, useCallback } from "react";
import type {
  PricingSnapshot,
  MarketSignal,
  MCPCallRecord,
  PriceComparison,
  ArbitrageOpportunity,
} from "@/lib/types";

type TabId = "pricing" | "intel" | "arbitrage" | "dossier" | "trace";

const TABS: { id: TabId; label: string }[] = [
  { id: "pricing", label: "Live Pricing" },
  { id: "arbitrage", label: "Arbitrage" },
  { id: "intel", label: "Market Intel" },
  { id: "dossier", label: "Dossier" },
  { id: "trace", label: "MCP Trace" },
];

export default function Dashboard() {
  const [tab, setTab] = useState<TabId>("pricing");
  const [loading, setLoading] = useState(false);
  const [pricing, setPricing] = useState<PricingSnapshot[]>([]);
  const [comparisons, setComparisons] = useState<PriceComparison[]>([]);
  const [arbitrage, setArbitrage] = useState<ArbitrageOpportunity[]>([]);
  const [signals, setSignals] = useState<MarketSignal[]>([]);
  const [mcpLog, setMcpLog] = useState<MCPCallRecord[]>([]);
  const [mcpSummary, setMcpSummary] = useState<Record<string, unknown> | null>(null);
  const [lastScan, setLastScan] = useState<string>("");

  const runScan = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ providers: ["runpod", "vastai", "lambda", "coreweave", "fluidstack", "tensordock"] }),
      });
      const data = await res.json();
      setPricing(data.pricing ?? []);
      setComparisons(data.comparisons ?? []);
      setArbitrage(data.arbitrage ?? []);
      setMcpLog((prev) => [...prev, ...(data.mcp_call_log ?? [])]);
      setMcpSummary(data.mcp_summary ?? null);
      setLastScan(new Date().toLocaleTimeString());
    } catch (e) {
      console.error("Scan failed:", e);
    } finally {
      setLoading(false);
    }
  }, []);

  const runIntel = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch("/api/intel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const data = await res.json();
      setSignals(data.signals ?? []);
      setMcpLog((prev) => [...prev, ...(data.mcp_call_log ?? [])]);
      setLastScan(new Date().toLocaleTimeString());
    } catch (e) {
      console.error("Intel failed:", e);
    } finally {
      setLoading(false);
    }
  }, []);

  return (
    <div className="max-w-7xl mx-auto px-6 py-6">
      {/* Tabs */}
      <div className="flex gap-1 mb-6 border-b border-neutral-800 pb-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 rounded-t text-sm font-medium transition-colors ${
              tab === t.id
                ? "bg-neutral-800 text-white"
                : "text-neutral-500 hover:text-white hover:bg-neutral-900"
            }`}
          >
            {t.label}
            {t.id === "trace" && mcpLog.length > 0 && (
              <span className="ml-2 text-[10px] bg-emerald-900 text-emerald-400 px-1.5 py-0.5 rounded-full">
                {mcpLog.length}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Content */}
      {tab === "pricing" && (
        <PricingTab
          pricing={pricing}
          comparisons={comparisons}
          loading={loading}
          lastScan={lastScan}
          onScan={runScan}
        />
      )}
      {tab === "arbitrage" && <ArbitrageTab arbitrage={arbitrage} />}
      {tab === "intel" && (
        <IntelTab signals={signals} loading={loading} onScan={runIntel} />
      )}
      {tab === "dossier" && (
        <DossierTab
          pricing={pricing}
          comparisons={comparisons}
          arbitrage={arbitrage}
          signals={signals}
          mcpLog={mcpLog}
        />
      )}
      {tab === "trace" && <TraceTab log={mcpLog} summary={mcpSummary} />}
    </div>
  );
}

/* ── Pricing Tab ─────────────────────────────────────────── */

function PricingTab({
  pricing,
  comparisons,
  loading,
  lastScan,
  onScan,
}: {
  pricing: PricingSnapshot[];
  comparisons: PriceComparison[];
  loading: boolean;
  lastScan: string;
  onScan: () => void;
}) {
  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-xl font-bold">Live GPU Cloud Pricing</h2>
          <p className="text-sm text-neutral-500">
            Scraped via Bright Data MCP &middot; compared to baseline rates
            {lastScan && ` &middot; last scan: ${lastScan}`}
          </p>
        </div>
        <button
          onClick={onScan}
          disabled={loading}
          className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:bg-neutral-700 text-white text-sm rounded font-medium transition-colors"
        >
          {loading ? "Scanning..." : "Scan Now"}
        </button>
      </div>

      {comparisons.length === 0 && !loading && (
        <div className="text-center py-20 text-neutral-600">
          <p className="text-lg mb-2">No pricing data yet</p>
          <p className="text-sm">Click &quot;Scan Now&quot; to scrape live GPU pricing from cloud providers</p>
        </div>
      )}

      {comparisons.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-neutral-800 text-neutral-400">
                <th className="text-left py-2 px-3">GPU</th>
                <th className="text-left py-2 px-3">Provider</th>
                <th className="text-right py-2 px-3">Live $/hr</th>
                <th className="text-right py-2 px-3">Baseline</th>
                <th className="text-right py-2 px-3">Delta</th>
                <th className="text-right py-2 px-3">Save/mo</th>
              </tr>
            </thead>
            <tbody>
              {comparisons.map((c, i) => (
                <tr key={i} className="border-b border-neutral-900 hover:bg-neutral-900/50">
                  <td className="py-2 px-3 font-medium">{c.gpu}</td>
                  <td className="py-2 px-3 text-cyan-400">{c.provider}</td>
                  <td className="py-2 px-3 text-right">${c.live_price.toFixed(2)}</td>
                  <td className="py-2 px-3 text-right text-neutral-500">
                    ${c.baseline_price.toFixed(2)}
                  </td>
                  <td
                    className={`py-2 px-3 text-right font-medium ${
                      c.cheaper ? "text-emerald-400" : "text-red-400"
                    }`}
                  >
                    {c.delta_pct > 0 ? "" : "+"}
                    {c.delta_pct.toFixed(1)}%
                  </td>
                  <td
                    className={`py-2 px-3 text-right ${
                      c.savings_monthly_usd > 0 ? "text-emerald-400" : "text-red-400"
                    }`}
                  >
                    ${Math.abs(c.savings_monthly_usd).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {pricing.length > 0 && (
        <p className="mt-4 text-xs text-neutral-600">
          {pricing.length} GPU listings scraped from{" "}
          {[...new Set(pricing.map((p) => p.provider))].join(", ")}
        </p>
      )}
    </div>
  );
}

/* ── Arbitrage Tab ───────────────────────────────────────── */

function ArbitrageTab({ arbitrage }: { arbitrage: ArbitrageOpportunity[] }) {
  if (arbitrage.length === 0) {
    return (
      <div className="text-center py-20 text-neutral-600">
        <p className="text-lg mb-2">No arbitrage opportunities yet</p>
        <p className="text-sm">Run a pricing scan first to detect cross-provider price spreads</p>
      </div>
    );
  }

  return (
    <div>
      <h2 className="text-xl font-bold mb-4">Cross-Provider Arbitrage</h2>
      <div className="grid gap-4">
        {arbitrage.map((a, i) => (
          <div
            key={i}
            className="border border-neutral-800 rounded-lg p-4 hover:border-emerald-800 transition-colors"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="font-bold text-lg">{a.gpu}</span>
              <span className="text-emerald-400 font-bold text-lg">
                {a.spread_pct.toFixed(0)}% spread
              </span>
            </div>
            <div className="flex items-center gap-4 text-sm">
              <div>
                <span className="text-neutral-500">Cheapest:</span>{" "}
                <span className="text-emerald-400 font-medium">
                  {a.cheapest_provider} ${a.cheapest_rate.toFixed(2)}/hr
                </span>
              </div>
              <span className="text-neutral-700">&rarr;</span>
              <div>
                <span className="text-neutral-500">Most expensive:</span>{" "}
                <span className="text-red-400 font-medium">
                  {a.expensive_provider} ${a.expensive_rate.toFixed(2)}/hr
                </span>
              </div>
            </div>
            <p className="mt-2 text-sm text-neutral-400">
              Migration saves{" "}
              <span className="text-emerald-400 font-medium">
                ${a.annual_savings_per_gpu.toLocaleString()}/yr
              </span>{" "}
              per GPU
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ── Intel Tab ───────────────────────────────────────────── */

function IntelTab({
  signals,
  loading,
  onScan,
}: {
  signals: MarketSignal[];
  loading: boolean;
  onScan: () => void;
}) {
  const [filter, setFilter] = useState<string>("all");
  const categories = ["all", ...new Set(signals.map((s) => s.category))];
  const filtered =
    filter === "all" ? signals : signals.filter((s) => s.category === filter);

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold">Market Intelligence</h2>
        <button
          onClick={onScan}
          disabled={loading}
          className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:bg-neutral-700 text-white text-sm rounded font-medium transition-colors"
        >
          {loading ? "Searching..." : "Search Now"}
        </button>
      </div>

      {signals.length > 0 && (
        <div className="flex gap-2 mb-4">
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setFilter(cat)}
              className={`px-3 py-1 text-xs rounded ${
                filter === cat
                  ? "bg-neutral-700 text-white"
                  : "bg-neutral-900 text-neutral-500 hover:text-white"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      )}

      {filtered.length === 0 && !loading && (
        <div className="text-center py-20 text-neutral-600">
          <p className="text-lg mb-2">No market signals yet</p>
          <p className="text-sm">Click &quot;Search Now&quot; to scan for GPU market intelligence</p>
        </div>
      )}

      <div className="space-y-3">
        {filtered.map((s, i) => (
          <div
            key={i}
            className="border border-neutral-800 rounded-lg p-3 hover:border-neutral-700 transition-colors"
          >
            <div className="flex items-center gap-2 mb-1">
              <span
                className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                  s.sentiment > 0.2
                    ? "bg-emerald-900/50 text-emerald-400"
                    : s.sentiment < -0.2
                      ? "bg-red-900/50 text-red-400"
                      : "bg-yellow-900/50 text-yellow-400"
                }`}
              >
                {s.sentiment > 0.2
                  ? "BULLISH"
                  : s.sentiment < -0.2
                    ? "BEARISH"
                    : "NEUTRAL"}
              </span>
              <span className="text-[10px] bg-neutral-800 text-neutral-400 px-2 py-0.5 rounded">
                {s.category}
              </span>
              <span className="text-[10px] text-neutral-600">
                relevance: {s.relevance_score.toFixed(1)}
              </span>
            </div>
            <p className="text-sm font-medium">{s.headline}</p>
            {s.summary && (
              <p className="text-xs text-neutral-500 mt-1 line-clamp-2">
                {s.summary}
              </p>
            )}
            <div className="flex items-center gap-2 mt-1 text-[10px] text-neutral-600">
              <span>{s.source}</span>
              {s.url && (
                <a
                  href={s.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-cyan-600 hover:text-cyan-400"
                >
                  source
                </a>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ── Dossier Tab ─────────────────────────────────────────── */

function DossierTab({
  pricing,
  comparisons,
  arbitrage,
  signals,
  mcpLog,
}: {
  pricing: PricingSnapshot[];
  comparisons: PriceComparison[];
  arbitrage: ArbitrageOpportunity[];
  signals: MarketSignal[];
  mcpLog: MCPCallRecord[];
}) {
  const totalSavings = comparisons
    .filter((c) => c.savings_monthly_usd > 0)
    .reduce((s, c) => s + c.savings_monthly_usd, 0);

  const avgSentiment =
    signals.length > 0
      ? signals.reduce((s, sig) => s + sig.sentiment, 0) / signals.length
      : 0;

  const exportDossier = () => {
    const data = { pricing, comparisons, arbitrage, signals, mcpLog };
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `aluminati-eye-dossier-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (pricing.length === 0 && signals.length === 0) {
    return (
      <div className="text-center py-20 text-neutral-600">
        <p className="text-lg mb-2">No intelligence data yet</p>
        <p className="text-sm">Run a pricing scan and market intel search first</p>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-xl font-bold">Intelligence Dossier</h2>
        <button
          onClick={exportDossier}
          className="px-4 py-2 bg-neutral-800 hover:bg-neutral-700 text-white text-sm rounded font-medium"
        >
          Export JSON
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-4 gap-4 mb-6">
        <StatCard label="GPU Listings" value={pricing.length.toString()} />
        <StatCard
          label="Potential Savings"
          value={`$${totalSavings.toLocaleString()}/mo`}
          color="emerald"
        />
        <StatCard
          label="Market Sentiment"
          value={
            avgSentiment > 0.2
              ? "Bullish"
              : avgSentiment < -0.2
                ? "Bearish"
                : "Neutral"
          }
          color={
            avgSentiment > 0.2
              ? "emerald"
              : avgSentiment < -0.2
                ? "red"
                : "yellow"
          }
        />
        <StatCard label="MCP Calls" value={mcpLog.length.toString()} color="cyan" />
      </div>

      {/* Top arbitrage */}
      {arbitrage.length > 0 && (
        <div className="mb-6">
          <h3 className="font-bold mb-2">Top Arbitrage Opportunities</h3>
          {arbitrage.slice(0, 3).map((a, i) => (
            <div key={i} className="text-sm mb-1">
              <span className="text-emerald-400 font-medium">
                {a.gpu}: {a.spread_pct.toFixed(0)}% spread
              </span>{" "}
              &mdash; {a.cheapest_provider} ${a.cheapest_rate.toFixed(2)} vs{" "}
              {a.expensive_provider} ${a.expensive_rate.toFixed(2)} = $
              {a.annual_savings_per_gpu.toLocaleString()}/yr saved
            </div>
          ))}
        </div>
      )}

      {/* Top signals */}
      {signals.length > 0 && (
        <div>
          <h3 className="font-bold mb-2">Key Market Signals</h3>
          {signals.slice(0, 5).map((s, i) => (
            <div key={i} className="text-sm mb-1">
              <span
                className={
                  s.sentiment > 0.2
                    ? "text-emerald-400"
                    : s.sentiment < -0.2
                      ? "text-red-400"
                      : "text-yellow-400"
                }
              >
                [{s.category}]
              </span>{" "}
              {s.headline.slice(0, 100)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  color = "white",
}: {
  label: string;
  value: string;
  color?: string;
}) {
  const colorClass =
    color === "emerald"
      ? "text-emerald-400"
      : color === "red"
        ? "text-red-400"
        : color === "yellow"
          ? "text-yellow-400"
          : color === "cyan"
            ? "text-cyan-400"
            : "text-white";

  return (
    <div className="bg-neutral-900 border border-neutral-800 rounded-lg p-4">
      <p className="text-xs text-neutral-500 mb-1">{label}</p>
      <p className={`text-lg font-bold ${colorClass}`}>{value}</p>
    </div>
  );
}

/* ── MCP Trace Tab ───────────────────────────────────────── */

function TraceTab({
  log,
  summary,
}: {
  log: MCPCallRecord[];
  summary: Record<string, unknown> | null;
}) {
  if (log.length === 0) {
    return (
      <div className="text-center py-20 text-neutral-600">
        <p className="text-lg mb-2">No MCP calls recorded yet</p>
        <p className="text-sm">Run a scan or intel search to see Bright Data MCP tool calls</p>
      </div>
    );
  }

  return (
    <div>
      <h2 className="text-xl font-bold mb-4">Bright Data MCP Call Trace</h2>

      {summary && (
        <div className="grid grid-cols-4 gap-4 mb-6">
          <StatCard label="Total Calls" value={String(summary.total_calls ?? 0)} color="cyan" />
          <StatCard
            label="Success"
            value={String(summary.successful ?? 0)}
            color="emerald"
          />
          <StatCard
            label="Total Duration"
            value={`${Number(summary.total_duration_ms ?? 0).toFixed(0)}ms`}
          />
          <StatCard
            label="Data Scraped"
            value={`${(Number(summary.total_data_bytes ?? 0) / 1024).toFixed(0)}KB`}
          />
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-neutral-800 text-neutral-400">
              <th className="text-left py-2 px-3">#</th>
              <th className="text-left py-2 px-3">Tool</th>
              <th className="text-left py-2 px-3">Arguments</th>
              <th className="text-right py-2 px-3">Duration</th>
              <th className="text-right py-2 px-3">Data Size</th>
              <th className="text-center py-2 px-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {log.map((c, i) => (
              <tr key={i} className="border-b border-neutral-900 hover:bg-neutral-900/50">
                <td className="py-2 px-3 text-neutral-600">{i + 1}</td>
                <td className="py-2 px-3 text-cyan-400 font-mono text-xs">
                  {c.tool}
                </td>
                <td className="py-2 px-3 text-neutral-500 font-mono text-xs max-w-xs truncate">
                  {JSON.stringify(c.arguments).slice(0, 80)}
                </td>
                <td className="py-2 px-3 text-right">{c.duration_ms.toFixed(0)}ms</td>
                <td className="py-2 px-3 text-right">
                  {(c.result_size / 1024).toFixed(1)}KB
                </td>
                <td className="py-2 px-3 text-center">
                  {c.success ? (
                    <span className="text-emerald-400">OK</span>
                  ) : (
                    <span className="text-red-400" title={c.error}>
                      FAIL
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
