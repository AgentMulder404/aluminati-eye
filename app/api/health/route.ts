import { NextResponse } from "next/server";

export function GET() {
  return NextResponse.json({
    status: "ok",
    service: "aluminati-eye",
    version: "0.1.0",
    brightdata_configured: !!process.env.BRIGHTDATA_API_TOKEN,
    anthropic_configured: !!process.env.ANTHROPIC_API_KEY,
  });
}
