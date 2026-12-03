"""Safe, allowlisted facts extracted from llama-server startup output."""

from __future__ import annotations

import re
from pathlib import Path

_BACKEND_RE = re.compile(
    r"^\s*ggml_(cuda|vulkan|metal|cpu|sycl|hip|opencl|rpc|musa)\s*:", re.I | re.M
)
_DEVICE_RE = re.compile(
    r"^\s*ggml_(?:cuda|vulkan|metal|sycl|hip|opencl|rpc|musa)\s*:\s*Using device:\s*"
    r"((?:NVIDIA(?:\s+GeForce)?|AMD\s+Radeon|"
    r"Intel\s+(?:Arc|UHD|Iris)|Apple)\s+[A-Za-z0-9][A-Za-z0-9 ._-]{0,49})(?=\s*\(|$)",
    re.I | re.M,
)
_OFFLOAD_RE = re.compile(
    r"^\s*load_tensors:\s*offloaded\s+(\d+)\s*/\s*(\d+)\s+layers?\s+to\s+GPU\b",
    re.I | re.M,
)
_LOAD_TIME_RE = re.compile(
    r"^\s*llama_print_timings:\s*load time\s*=\s*(\d+(?:\.\d+)?)\s*ms\b",
    re.I | re.M,
)
_PROMPT_RATE_RE = re.compile(
    r"^\s*llama_print_timings:\s*prompt eval time\s*=\s*[\d.]+\s*ms\b.*?"
    r"\b([\d.]+)\s+tokens per second\b",
    re.I | re.M,
)
_EVAL_RATE_RE = re.compile(
    r"^\s*llama_print_timings:\s*eval time\s*=\s*[\d.]+\s*ms\b.*?"
    r"\b([\d.]+)\s+tokens per second\b",
    re.I | re.M,
)


def summarize_llama_startup_output(output: str) -> str:
    """Return only fixed labels and values matching known server log formats."""
    fields: list[str] = []
    patterns = (
        ("backend", _BACKEND_RE),
        ("device", _DEVICE_RE),
        ("offloaded", _OFFLOAD_RE),
        ("load_ms", _LOAD_TIME_RE),
        ("prompt_eval_tok_s", _PROMPT_RATE_RE),
        ("eval_tok_s", _EVAL_RATE_RE),
    )
    for label, pattern in patterns:
        match = pattern.search(output)
        if match is None:
            continue
        if label == "offloaded":
            value = f"{match.group(1)}/{match.group(2)}"
        else:
            value = re.sub(r"\s+", " ", match.group(1)).strip()
            if label == "backend":
                value = value.lower()
        fields.append(f"{label}={value}")
    return " ".join(fields) if fields else "no allowlisted fields"


def summarize_llama_startup_log(path: Path) -> str:
    """Read runtime output but return no raw lines or unrecognized values."""
    try:
        output = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "no allowlisted fields"
    return summarize_llama_startup_output(output)
