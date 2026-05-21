import { NextRequest, NextResponse } from "next/server";
import { scrapeAsMarkdown, getBaselineRate } from "@/lib/brightdata";
import Anthropic from "@anthropic-ai/sdk";
import type { PricingSnapshot, MCPCallRecord, PriceComparison, ArbitrageOpportunity } from "@/lib/types";

const PROVIDER_URLS: Record<string, string> = {
  runpod: "https://www.runpod.io/pricing",
  vastai: "https://vast.ai/pricing",
  lambda: "https://lambdalabs.com/service/gpu-cloud",
  coreweave: "https://www.coreweave.com/pricing",
  fluidstack: "https://www.fluidstack.io/pricing",
  tensordock: "https://www.tensordock.com/pricing",
};

const GPU_ALIASES: Record<string, string[]> = {
  "H100 SXM": ["H100", "H100-SXM", "H100 SXM5", "H100 80GB SXM", "H100 SXM 80GB"],
  "H100 PCIe": ["H100 PCIe", "H100-PCIe"],
  "A100 SXM 80GB": ["A100", "A100 80GB", "A100 SXM"],
  "A100 SXM 40GB": ["A100 40GB"],
  "A100 PCIe 80GB": ["A100 PCIe", "A100 PCIe 80GB"],
  "RTX 4090": ["4090", "GeForce RTX 4090"],
  "RTX 6000 Ada": ["RTX 6000", "6000 Ada"],
  "L40S": ["L40S", "NVIDIA L40S"],
  "AMD MI300X": ["MI300X", "Instinct MI300X"],
  "T4": ["Tesla T4", "NVIDIA T4"],
};

function normalizeGPU(raw: string): string {
  const lower = raw.toLowerCase().trim();
  for (const [canonical, aliases] of Object.entries(GPU_ALIASES)) {
    if (lower === canonical.toLowerCase()) return canonical;
    for (const alias of aliases) {
      if (lower.includes(alias.toLowerCase()) || alias.toLowerCase().includes(lower)) {
        return canonical;
      }
    }
  }
  return raw.trim();
}

async function parseWithClaude(
  provider: string,
  markdown: string,
): Promise<Array<{ gpu_type: string; hourly_rate: number; spot_price: number | null; availability: string }>> {
  const apiKey = process.env.ANTHROPIC_API_KEY;
  if (!apiKey) return [];

  const client = new Anthropic({ apiKey });
  const resp = await client.messages.create({
    model: "claude-sonnet-4-6",
    max_tokens: 2000,
    messages: [
      {
        role: "user",
        content: `Extract GPU pricing from this ${provider} pricing page.
Return a JSON array where each element has:
- "gpu_type": GPU model name (e.g. "H100 SXM", "A100 80GB", "RTX 4090")
- "hourly_rate": price in USD per hour (number)
- "spot_price": spot/community price if listed, else null
- "availability": "available", "limited", or "sold_out"

Only include GPU/accelerator entries. Skip CPU-only instances.
Return ONLY the JSON array, no other text.

${markdown.slice(0, 8000)}`,
      },
    ],
  });

  let text = resp.content[0].type === "text" ? resp.content[0].text.trim() : "";
  if (text.startsWith("```")) {
    text = text.split("\n").slice(1).join("\n").replace(/```\s*$/, "").trim();
  }
  return JSON.parse(text);
}

export async function POST(req: NextRequest) {
  const body = await req.json().catch(() => ({}));
  const providers: string[] = body.providers ?? Object.keys(PROVIDER_URLS);

  const allLogs: MCPCallRecord[] = [];
  const allPricing: PricingSnapshot[] = [];

  const scrapePromises = providers.map(async (provider) => {
    const url = PROVIDER_URLS[provider];
    if (!url) return;

    const { markdown, log } = await scrapeAsMarkdown(url);
    allLogs.push(log);

    if (!markdown) return;

    try {
      const items = await parseWithClaude(provider, markdown);
      for (const item of items) {
        const gpu = normalizeGPU(item.gpu_type);
        allPricing.push({
          provider,
          gpu_type: gpu,
          hourly_rate: item.hourly_rate,
          spot_price: item.spot_price,
          availability: item.availability ?? "unknown",
          region: "",
          source_url: url,
          mcp_tool_used: "scrape_as_markdown",
          scraped_at: Date.now() / 1000,
        });
      }
    } catch {
      // Claude parse failed — skip this provider
    }
  });

  await Promise.all(scrapePromises);

  const comparisons: PriceComparison[] = [];
  for (const snap of allPricing) {
    const baseline = getBaselineRate(snap.gpu_type);
    if (baseline === undefined) continue;
    const deltaPct = baseline > 0 ? ((1 - snap.hourly_rate / baseline) * 100) : 0;
    comparisons.push({
      gpu: snap.gpu_type,
      provider: snap.provider,
      live_price: snap.hourly_rate,
      baseline_price: baseline,
      delta_pct: Math.round(deltaPct * 10) / 10,
      savings_monthly_usd: Math.round((baseline - snap.hourly_rate) * 730 * 100) / 100,
      cheaper: snap.hourly_rate < baseline,
    });
  }
  comparisons.sort((a, b) => b.delta_pct - a.delta_pct);

  const byGpu: Record<string, PricingSnapshot[]> = {};
  for (const snap of allPricing) {
    (byGpu[snap.gpu_type] ??= []).push(snap);
  }
  const arbitrage: ArbitrageOpportunity[] = [];
  for (const [gpu, snaps] of Object.entries(byGpu)) {
    if (snaps.length < 2) continue;
    snaps.sort((a, b) => a.hourly_rate - b.hourly_rate);
    const cheapest = snaps[0];
    const expensive = snaps[snaps.length - 1];
    const spread = expensive.hourly_rate > 0
      ? Math.round((1 - cheapest.hourly_rate / expensive.hourly_rate) * 1000) / 10
      : 0;
    if (spread < 5) continue;
    arbitrage.push({
      gpu,
      cheapest_provider: cheapest.provider,
      cheapest_rate: cheapest.hourly_rate,
      expensive_provider: expensive.provider,
      expensive_rate: expensive.hourly_rate,
      spread_pct: spread,
      annual_savings_per_gpu:
        Math.round((expensive.hourly_rate - cheapest.hourly_rate) * 730 * 12 * 100) / 100,
    });
  }
  arbitrage.sort((a, b) => b.spread_pct - a.spread_pct);

  return NextResponse.json({
    pricing: allPricing,
    comparisons,
    arbitrage,
    mcp_summary: {
      total_calls: allLogs.length,
      successful: allLogs.filter((l) => l.success).length,
      failed: allLogs.filter((l) => !l.success).length,
      total_duration_ms: allLogs.reduce((s, l) => s + l.duration_ms, 0),
      total_data_bytes: allLogs.reduce((s, l) => s + l.result_size, 0),
      tools_used: [...new Set(allLogs.map((l) => l.tool))],
    },
    mcp_call_log: allLogs,
  });
}
