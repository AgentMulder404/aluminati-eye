/**
 * Bright Data API wrapper for Next.js API routes.
 *
 * Uses Bright Data Web Unlocker API for scraping and SERP API for search.
 * Each call is logged with timing for hackathon demo visibility.
 */

import type { MCPCallRecord } from "./types";

const API_TOKEN = process.env.BRIGHTDATA_API_TOKEN ?? "";
const WEB_UNLOCKER_ZONE =
  process.env.BRIGHTDATA_WEB_UNLOCKER_ZONE ?? "mcp_unlocker";

function makeRecord(
  tool: string,
  args: Record<string, unknown>,
): MCPCallRecord {
  return {
    tool,
    arguments: args,
    duration_ms: 0,
    result_size: 0,
    timestamp: Date.now() / 1000,
    success: false,
  };
}

export async function scrapeAsMarkdown(
  url: string,
): Promise<{ markdown: string; log: MCPCallRecord }> {
  const record = makeRecord("scrape_as_markdown", { url });
  const t0 = Date.now();

  try {
    const resp = await fetch(
      `https://api.brightdata.com/request?zone=${WEB_UNLOCKER_ZONE}&url=${encodeURIComponent(url)}&format=raw`,
      {
        method: "GET",
        headers: {
          Authorization: `Bearer ${API_TOKEN}`,
        },
      },
    );

    const text = await resp.text();
    record.duration_ms = Date.now() - t0;
    record.result_size = text.length;
    record.success = resp.ok;
    if (!resp.ok) record.error = `HTTP ${resp.status}`;

    return { markdown: text, log: record };
  } catch (e) {
    record.duration_ms = Date.now() - t0;
    record.error = String(e);
    return { markdown: "", log: record };
  }
}

export async function searchEngine(
  query: string,
): Promise<{ results: string; log: MCPCallRecord }> {
  const record = makeRecord("search_engine", { query });
  const t0 = Date.now();

  try {
    const resp = await fetch(
      `https://api.brightdata.com/serp/req?zone=${WEB_UNLOCKER_ZONE}&query=${encodeURIComponent(query)}&format=json`,
      {
        method: "GET",
        headers: {
          Authorization: `Bearer ${API_TOKEN}`,
        },
      },
    );

    const text = await resp.text();
    record.duration_ms = Date.now() - t0;
    record.result_size = text.length;
    record.success = resp.ok;
    if (!resp.ok) record.error = `HTTP ${resp.status}`;

    return { results: text, log: record };
  } catch (e) {
    record.duration_ms = Date.now() - t0;
    record.error = String(e);
    return { results: "", log: record };
  }
}

const BASELINE_GPU_RATES: Record<string, number> = {
  "H100 SXM": 3.99,
  "H100 PCIe": 2.49,
  "H200 SXM": 4.99,
  "A100 SXM 80GB": 1.89,
  "A100 SXM 40GB": 1.49,
  "A100 PCIe 80GB": 1.59,
  "RTX 4090": 0.59,
  "L40S": 1.29,
  "L40": 0.99,
  "A10G": 0.50,
  "T4": 0.37,
  "V100 32GB": 0.80,
  "AMD MI300X": 3.50,
  "AMD MI325X": 4.20,
  "AMD MI250X": 2.50,
};

export function getBaselineRate(gpu: string): number | undefined {
  return BASELINE_GPU_RATES[gpu];
}

export function getAllBaselineRates(): Record<string, number> {
  return { ...BASELINE_GPU_RATES };
}
