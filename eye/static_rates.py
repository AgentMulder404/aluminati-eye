"""Baseline GPU pricing and specs — static reference data for comparison.

These are representative market rates as of 2026 Q1. The Eye compares
live-scraped prices against these baselines to detect savings opportunities.
"""
from __future__ import annotations

BASELINE_GPU_RATES: dict[str, float] = {
    "H100 SXM": 3.99,
    "H100 PCIe": 2.49,
    "H200 SXM": 4.99,
    "A100 SXM 80GB": 1.89,
    "A100 SXM 40GB": 1.49,
    "A100 PCIe 80GB": 1.59,
    "A100 PCIe 40GB": 1.29,
    "RTX 4090": 0.59,
    "RTX 6000 Ada": 0.89,
    "L40S": 1.29,
    "L40": 0.99,
    "A10G": 0.50,
    "T4": 0.37,
    "V100 32GB": 0.80,
    "V100 16GB": 0.70,
    "AMD MI300X": 3.50,
    "AMD MI325X": 4.20,
    "AMD MI250X": 2.50,
    "AMD MI210": 1.10,
}

HOURS_PER_MONTH = 730

GPU_SPECS: dict[str, dict] = {
    "H100 SXM": {
        "tdp_w": 700, "fp16_tflops": 989, "memory_gb": 80,
        "memory_bw_gbps": 3350, "family": "Hopper",
    },
    "H200 SXM": {
        "tdp_w": 700, "fp16_tflops": 989, "memory_gb": 141,
        "memory_bw_gbps": 4800, "family": "Hopper",
    },
    "A100 SXM 80GB": {
        "tdp_w": 400, "fp16_tflops": 312, "memory_gb": 80,
        "memory_bw_gbps": 2039, "family": "Ampere",
    },
    "A100 SXM 40GB": {
        "tdp_w": 400, "fp16_tflops": 312, "memory_gb": 40,
        "memory_bw_gbps": 1555, "family": "Ampere",
    },
    "RTX 4090": {
        "tdp_w": 450, "fp16_tflops": 165, "memory_gb": 24,
        "memory_bw_gbps": 1008, "family": "Ada Lovelace",
    },
    "L40S": {
        "tdp_w": 350, "fp16_tflops": 362, "memory_gb": 48,
        "memory_bw_gbps": 864, "family": "Ada Lovelace",
    },
    "AMD MI300X": {
        "tdp_w": 750, "fp16_tflops": 1307, "memory_gb": 192,
        "memory_bw_gbps": 5300, "family": "CDNA3",
    },
    "AMD MI250X": {
        "tdp_w": 500, "fp16_tflops": 383, "memory_gb": 128,
        "memory_bw_gbps": 3277, "family": "CDNA2",
    },
    "T4": {
        "tdp_w": 70, "fp16_tflops": 65, "memory_gb": 16,
        "memory_bw_gbps": 300, "family": "Turing",
    },
}

GPU_ALIASES: dict[str, list[str]] = {
    "H100 SXM": ["H100", "H100-SXM", "H100 SXM5", "H100 80GB SXM"],
    "H100 PCIe": ["H100 PCIe", "H100-PCIe"],
    "H200 SXM": ["H200", "H200-SXM"],
    "A100 SXM 80GB": ["A100", "A100 80GB", "A100-SXM4-80GB", "A100 SXM"],
    "A100 SXM 40GB": ["A100 40GB", "A100-SXM4-40GB"],
    "A100 PCIe 80GB": ["A100 PCIe", "A100 PCIe 80GB"],
    "RTX 4090": ["4090", "GeForce RTX 4090"],
    "RTX 6000 Ada": ["RTX 6000", "6000 Ada"],
    "L40S": ["L40S", "NVIDIA L40S"],
    "AMD MI300X": ["MI300X", "Instinct MI300X"],
    "AMD MI250X": ["MI250X", "Instinct MI250X"],
    "T4": ["Tesla T4", "NVIDIA T4"],
}


def normalize_gpu_name(raw: str) -> str:
    raw_lower = raw.lower().strip()
    for canonical, aliases in GPU_ALIASES.items():
        if raw_lower == canonical.lower():
            return canonical
        for alias in aliases:
            if alias.lower() in raw_lower or raw_lower in alias.lower():
                return canonical
    return raw.strip()
