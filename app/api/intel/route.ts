import { NextRequest, NextResponse } from "next/server";
import { searchEngine } from "@/lib/brightdata";
import Anthropic from "@anthropic-ai/sdk";
import type { MarketSignal, MCPCallRecord } from "@/lib/types";

const DEFAULT_QUERIES = [
  "NVIDIA GPU cloud pricing changes 2026",
  "AMD MI300X availability supply chain",
  "GPU spot pricing trends AI infrastructure",
  "NVIDIA earnings datacenter GPU revenue",
  "GPU cloud comparison runpod lambda coreweave pricing",
];

function classifyCategory(text: string): string {
  const lower = text.toLowerCase();
  if (["price", "cost", "pricing", "rate"].some((w) => lower.includes(w)))
    return "pricing";
  if (["supply", "shortage", "availability", "chip"].some((w) => lower.includes(w)))
    return "supply_chain";
  if (["earnings", "revenue", "quarterly", "profit"].some((w) => lower.includes(w)))
    return "earnings";
  if (["regulation", "policy", "tariff", "export"].some((w) => lower.includes(w)))
    return "policy";
  return "general";
}

export async function POST(req: NextRequest) {
  const body = await req.json().catch(() => ({}));
  const queries: string[] = body.queries ?? DEFAULT_QUERIES;

  const allLogs: MCPCallRecord[] = [];
  const allSignals: MarketSignal[] = [];
  const seenUrls = new Set<string>();

  const tasks = queries.map(async (query) => {
    const { results, log } = await searchEngine(query);
    allLogs.push(log);
    if (!results) return;

    try {
      const data = JSON.parse(results);
      const items = Array.isArray(data) ? data : data.results ?? data.organic ?? [];
      for (const item of items) {
        const url = item.url ?? item.link ?? "";
        if (seenUrls.has(url)) continue;
        seenUrls.add(url);

        const title = item.title ?? "";
        const snippet = item.snippet ?? item.description ?? "";
        allSignals.push({
          source: item.source ?? item.domain ?? "web",
          headline: title,
          url,
          summary: snippet,
          sentiment: 0,
          relevance_score: 0.5,
          category: classifyCategory(title + " " + snippet),
          mcp_tool_used: "search_engine",
          scraped_at: Date.now() / 1000,
        });
      }
    } catch {
      const lines = results.split("\n").filter((l: string) => l.trim().length > 20);
      for (const line of lines.slice(0, 5)) {
        allSignals.push({
          source: "web",
          headline: line.replace(/^[-*]\s*/, "").slice(0, 200),
          url: "",
          summary: "",
          sentiment: 0,
          relevance_score: 0.3,
          category: "general",
          mcp_tool_used: "search_engine",
          scraped_at: Date.now() / 1000,
        });
      }
    }
  });

  await Promise.all(tasks);

  const apiKey = process.env.ANTHROPIC_API_KEY;
  if (apiKey && allSignals.length > 0) {
    try {
      const client = new Anthropic({ apiKey });
      const batch = allSignals.slice(0, 20).map((s) => ({
        headline: s.headline,
        summary: s.summary,
      }));
      const resp = await client.messages.create({
        model: "claude-sonnet-4-6",
        max_tokens: 1500,
        messages: [
          {
            role: "user",
            content: `Analyze sentiment and relevance of these GPU market signals.
Return a JSON array with one object per signal:
- "index": 0-based index
- "sentiment": float from -1.0 (bearish for GPU costs) to 1.0 (bullish/costs rising)
- "relevance": float from 0.0 to 1.0

Return ONLY the JSON array.

${JSON.stringify(batch, null, 2)}`,
          },
        ],
      });

      let text = resp.content[0].type === "text" ? resp.content[0].text.trim() : "";
      if (text.startsWith("```"))
        text = text.split("\n").slice(1).join("\n").replace(/```\s*$/, "").trim();
      const scored: Array<{ index: number; sentiment: number; relevance: number }> =
        JSON.parse(text);
      for (const item of scored) {
        if (item.index >= 0 && item.index < allSignals.length) {
          allSignals[item.index].sentiment = item.sentiment;
          allSignals[item.index].relevance_score = item.relevance;
        }
      }
    } catch {
      // sentiment analysis failed — signals still returned without scores
    }
  }

  allSignals.sort((a, b) => b.relevance_score - a.relevance_score);

  return NextResponse.json({
    signals: allSignals,
    mcp_summary: {
      total_calls: allLogs.length,
      total_duration_ms: allLogs.reduce((s, l) => s + l.duration_ms, 0),
      tools_used: [...new Set(allLogs.map((l) => l.tool))],
    },
    mcp_call_log: allLogs,
  });
}
