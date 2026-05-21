"""Aluminati Eye CLI — GPU intelligence oracle powered by Bright Data MCP.

Usage:
    eye scan                              # scrape GPU pricing from all providers
    eye scan --providers runpod lambda     # specific providers only
    eye scan --json                       # JSON output with MCP call log
    eye intel                             # market intelligence search
    eye intel --query "GPU spot trends"   # custom query
    eye report                            # full intelligence dossier
    eye report --format json -o out.json  # export dossier as JSON
    eye watch --interval 1800             # daemon mode (30 min cycles)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from typing import Optional

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    _rich = True
except ImportError:
    _rich = False


def make_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="eye",
        description="Aluminati Eye — GPU intelligence oracle (Bright Data MCP)",
    )
    p.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    sub = p.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Scrape live GPU cloud pricing")
    scan.add_argument(
        "--providers", nargs="+",
        default=["runpod", "vastai", "lambda", "coreweave", "fluidstack", "tensordock"],
        help="Providers to scrape",
    )
    scan.add_argument("--json", action="store_true", dest="json_output")

    intel = sub.add_parser("intel", help="Market intelligence search")
    intel.add_argument("--query", "-q", default=None, help="Custom search query")
    intel.add_argument("--json", action="store_true", dest="json_output")

    report = sub.add_parser("report", help="Generate intelligence dossier")
    report.add_argument("--format", choices=["json", "markdown"], default="markdown")
    report.add_argument("--output", "-o", default=None, help="Output file path")

    watch = sub.add_parser("watch", help="Daemon: continuous monitoring")
    watch.add_argument("--interval", type=int, default=1800, help="Seconds between scans (default: 1800)")

    return p


async def _run_scan(args: argparse.Namespace) -> int:
    from eye.mcp_client import BrightDataMCPClient
    from eye.agents.watcher import WatcherAgent
    from eye.config import get_config

    cfg = get_config()
    mcp = BrightDataMCPClient()

    try:
        await mcp.connect()
    except Exception as e:
        print(f"Failed to connect to Bright Data MCP: {e}", file=sys.stderr)
        print("Make sure BRIGHTDATA_API_TOKEN is set and Node.js 18+ is installed.", file=sys.stderr)
        return 1

    try:
        watcher = WatcherAgent(mcp, cfg["anthropic_api_key"])
        pricing = await watcher.pricing_only(args.providers)
        comparisons = watcher.compare_pricing(pricing)

        if args.json_output:
            output = {
                "pricing": [p.to_dict() for p in pricing],
                "comparisons": comparisons,
                "mcp_summary": mcp.get_call_summary(),
                "mcp_call_log": [c.to_dict() for c in mcp.get_call_log()],
            }
            print(json.dumps(output, indent=2))
        elif _rich:
            _print_scan_rich(pricing, comparisons, mcp)
        else:
            _print_scan_plain(pricing, comparisons, mcp)
    finally:
        await mcp.disconnect()

    return 0


async def _run_intel(args: argparse.Namespace) -> int:
    from eye.mcp_client import BrightDataMCPClient
    from eye.agents.watcher import WatcherAgent
    from eye.config import get_config

    cfg = get_config()
    mcp = BrightDataMCPClient()

    try:
        await mcp.connect()
    except Exception as e:
        print(f"Failed to connect to Bright Data MCP: {e}", file=sys.stderr)
        return 1

    try:
        watcher = WatcherAgent(mcp, cfg["anthropic_api_key"])
        queries = [args.query] if args.query else None
        signals = await watcher.intel_only(queries)

        if hasattr(args, "json_output") and args.json_output:
            output = {
                "signals": [s.to_dict() for s in signals],
                "mcp_summary": mcp.get_call_summary(),
                "mcp_call_log": [c.to_dict() for c in mcp.get_call_log()],
            }
            print(json.dumps(output, indent=2))
        elif _rich:
            _print_intel_rich(signals, mcp)
        else:
            _print_intel_plain(signals, mcp)
    finally:
        await mcp.disconnect()

    return 0


async def _run_report(args: argparse.Namespace) -> int:
    from eye.mcp_client import BrightDataMCPClient
    from eye.agents.watcher import WatcherAgent
    from eye.agents.analyzer import AnalyzerAgent
    from eye.agents.oracle import OracleAgent
    from eye.models import IntelDossier
    from eye.config import get_config

    cfg = get_config()
    mcp = BrightDataMCPClient()

    try:
        await mcp.connect()
    except Exception as e:
        print(f"Failed to connect to Bright Data MCP: {e}", file=sys.stderr)
        return 1

    try:
        watcher = WatcherAgent(mcp, cfg["anthropic_api_key"])
        pricing, signals = await watcher.full_scan()

        analyzer = AnalyzerAgent()
        analysis = analyzer.analyze(pricing, signals)

        recs = []
        if cfg["anthropic_api_key"]:
            oracle = OracleAgent(cfg["anthropic_api_key"])
            recs = await oracle.reason(analysis, pricing, signals)

        total_savings = sum(r.estimated_savings_usd for r in recs)
        avg_confidence = sum(r.confidence for r in recs) / len(recs) if recs else 0

        dossier = IntelDossier(
            pricing_data=pricing,
            market_signals=signals,
            recommendations=recs,
            total_estimated_savings_usd=round(total_savings, 2),
            confidence_score=round(avg_confidence, 2),
            mcp_calls_made=len(mcp.get_call_log()),
            mcp_call_log=mcp.get_call_log(),
        )

        if args.format == "json":
            content = json.dumps(dossier.to_dict(), indent=2)
        else:
            content = _render_dossier_markdown(dossier, analysis)

        if args.output:
            with open(args.output, "w") as f:
                f.write(content)
            print(f"Dossier written to {args.output}")
        else:
            print(content)
    finally:
        await mcp.disconnect()

    return 0


async def _run_watch(args: argparse.Namespace) -> int:
    from eye.mcp_client import BrightDataMCPClient
    from eye.agents.watcher import WatcherAgent
    from eye.agents.analyzer import AnalyzerAgent
    from eye.config import get_config

    cfg = get_config()
    cycle = 0
    print(f"Aluminati Eye — watching every {args.interval}s (Ctrl+C to stop)")

    while True:
        cycle += 1
        print(f"\n--- Scan cycle {cycle} ---")
        mcp = BrightDataMCPClient()
        try:
            await mcp.connect()
            watcher = WatcherAgent(mcp, cfg["anthropic_api_key"])
            pricing = await watcher.pricing_only()
            comparisons = watcher.compare_pricing(pricing)

            if _rich:
                _print_scan_rich(pricing, comparisons, mcp)
            else:
                _print_scan_plain(pricing, comparisons, mcp)
        except Exception as e:
            print(f"Scan failed: {e}", file=sys.stderr)
        finally:
            try:
                await mcp.disconnect()
            except Exception:
                pass

        await asyncio.sleep(args.interval)


def _print_scan_rich(pricing, comparisons, mcp):
    console = Console()

    table = Table(title="Live GPU Cloud Pricing", show_lines=False, border_style="dim")
    table.add_column("GPU", style="bold white")
    table.add_column("Provider", style="cyan")
    table.add_column("Live $/hr", justify="right")
    table.add_column("Spot $/hr", justify="right", style="dim")
    table.add_column("Baseline", justify="right", style="dim")
    table.add_column("Delta", justify="right")
    table.add_column("Monthly Savings", justify="right")

    for c in comparisons:
        delta_style = "green" if c["cheaper"] else "red"
        sign = "" if c["delta_pct"] >= 0 else "+"
        snap = next((p for p in pricing if p.gpu_type == c["gpu"] and p.provider == c["provider"]), None)
        spot = f"${snap.spot_price:.2f}" if snap and snap.spot_price else "—"

        table.add_row(
            c["gpu"],
            c["provider"],
            f"${c['live_price']:.2f}",
            spot,
            f"${c['baseline_price']:.2f}",
            f"[{delta_style}]{sign}{c['delta_pct']:.1f}%[/]",
            f"[{delta_style}]${c['savings_monthly_usd']:,.0f}[/]" if c["savings_monthly_usd"] != 0 else "—",
        )

    console.print()
    console.print(table)

    summary = mcp.get_call_summary()
    console.print(
        f"\n  [dim]Bright Data MCP:[/] {summary['total_calls']} calls, "
        f"{summary['total_data_bytes']:,} bytes scraped in {summary['total_duration_ms']:.0f}ms"
    )
    console.print(f"  [dim]Tools used:[/] {', '.join(summary['tools_used'])}")
    console.print()


def _print_scan_plain(pricing, comparisons, mcp):
    print("\nLive GPU Cloud Pricing")
    print("-" * 80)
    fmt = "{:<18} {:<12} {:>8} {:>8} {:>8} {:>8}"
    print(fmt.format("GPU", "Provider", "Live", "Baseline", "Delta", "Save/mo"))
    for c in comparisons:
        print(fmt.format(
            c["gpu"][:18], c["provider"][:12],
            f"${c['live_price']:.2f}", f"${c['baseline_price']:.2f}",
            f"{c['delta_pct']:.1f}%", f"${c['savings_monthly_usd']:,.0f}",
        ))
    summary = mcp.get_call_summary()
    print(f"\nMCP: {summary['total_calls']} calls, {summary['total_data_bytes']:,} bytes")


def _print_intel_rich(signals, mcp):
    console = Console()
    console.print("\n[bold]Market Intelligence[/]\n")
    for s in signals[:15]:
        badge = "[green]BULLISH[/]" if s.sentiment > 0.2 else "[red]BEARISH[/]" if s.sentiment < -0.2 else "[yellow]NEUTRAL[/]"
        console.print(f"  {badge} [{s.category}] {s.headline[:100]}")
        if s.source:
            console.print(f"    [dim]{s.source} — relevance: {s.relevance_score:.1f}[/]")

    summary = mcp.get_call_summary()
    console.print(f"\n  [dim]MCP: {summary['total_calls']} calls[/]")


def _print_intel_plain(signals, mcp):
    print("\nMarket Intelligence")
    print("-" * 60)
    for s in signals[:15]:
        tag = "+" if s.sentiment > 0.2 else "-" if s.sentiment < -0.2 else "~"
        print(f"  [{tag}] [{s.category}] {s.headline[:80]}")


def _render_dossier_markdown(dossier, analysis) -> str:
    lines = [
        "# Aluminati Eye — Intelligence Dossier",
        "",
        f"Generated: {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(dossier.generated_at))}",
        f"MCP Calls: {dossier.mcp_calls_made} | "
        f"Confidence: {dossier.confidence_score:.0%} | "
        f"Total Potential Savings: ${dossier.total_estimated_savings_usd:,.2f}/mo",
        "",
        "## Pricing Analysis",
        "",
    ]

    for item in analysis.get("price_analysis", [])[:10]:
        direction = "cheaper" if item["delta_pct"] > 0 else "more expensive"
        lines.append(
            f"- **{item['gpu']}** on {item['provider']}: "
            f"${item['live_rate']:.2f}/hr ({item['delta_pct']:.1f}% {direction} than baseline)"
        )

    lines.extend(["", "## Arbitrage Opportunities", ""])
    for arb in analysis.get("arbitrage_opportunities", [])[:5]:
        lines.append(
            f"- **{arb['gpu']}**: {arb['cheapest_provider']} ${arb['cheapest_rate']:.2f}/hr vs "
            f"{arb['expensive_provider']} ${arb['expensive_rate']:.2f}/hr → "
            f"**{arb['spread_pct']:.0f}% spread** (${arb['annual_savings_per_gpu']:,.0f}/yr per GPU)"
        )

    lines.extend(["", "## Market Signals", ""])
    direction = analysis.get("signal_summary", {}).get("market_direction", "unknown")
    lines.append(f"Overall market direction: **{direction}**")
    for sig in analysis.get("signal_summary", {}).get("top_signals", []):
        lines.append(f"- {sig['headline'][:100]} (sentiment: {sig['sentiment']:.2f})")

    lines.extend(["", "## Recommendations", ""])
    for i, r in enumerate(dossier.recommendations):
        lines.append(
            f"{i+1}. **[{r.priority}]** {r.action}\n"
            f"   {r.rationale}\n"
            f"   Savings: {r.estimated_savings_pct:.0f}% (${r.estimated_savings_usd:,.0f}/mo) | "
            f"Confidence: {r.confidence:.0%}"
        )

    lines.extend([
        "",
        "## MCP Call Trace",
        "",
        f"Total calls: {dossier.mcp_calls_made}",
        "",
        "| # | Tool | Duration | Data Size | Status |",
        "|---|------|----------|-----------|--------|",
    ])
    for i, c in enumerate(dossier.mcp_call_log):
        status = "OK" if c.success else f"FAIL: {c.error[:30]}"
        lines.append(f"| {i+1} | {c.tool} | {c.duration_ms:.0f}ms | {c.result_size:,}B | {status} |")

    lines.append("\n---\n*Powered by Aluminati Eye + Bright Data MCP*")
    return "\n".join(lines)


def run_eye(args: argparse.Namespace) -> int:
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(name)s %(levelname)s %(message)s")
    else:
        logging.basicConfig(level=logging.WARNING)

    if args.command == "scan":
        return asyncio.run(_run_scan(args))
    elif args.command == "intel":
        return asyncio.run(_run_intel(args))
    elif args.command == "report":
        return asyncio.run(_run_report(args))
    elif args.command == "watch":
        try:
            asyncio.run(_run_watch(args))
        except KeyboardInterrupt:
            print("\nStopped.")
        return 0
    else:
        print(f"Unknown command: {args.command}", file=sys.stderr)
        return 1


def main() -> None:
    parser = make_parser()
    args = parser.parse_args()
    sys.exit(run_eye(args))


if __name__ == "__main__":
    main()
