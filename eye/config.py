"""Configuration loader for Aluminati Eye."""
from __future__ import annotations

import os


def get_config() -> dict:
    return {
        "brightdata_api_token": os.getenv("BRIGHTDATA_API_TOKEN", ""),
        "brightdata_web_unlocker_zone": os.getenv("BRIGHTDATA_WEB_UNLOCKER_ZONE", "mcp_unlocker"),
        "anthropic_api_key": os.getenv("ANTHROPIC_API_KEY", ""),
        "brightdata_pro_mode": os.getenv("BRIGHTDATA_PRO_MODE", "true").lower() == "true",
    }
