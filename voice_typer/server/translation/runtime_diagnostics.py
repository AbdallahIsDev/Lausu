"""Safe, allowlisted facts extracted from llama-server startup output.

Two families of formats are matched, because the shipped translation runtime
and older builds print different lines:

* the current build (verified against a real ``llama-server.log`` on
  2026-12-03) prints ``resolve_fused_ops: layer N is assigned to device
  Vulkan0`` for device placement and ``slot print_timing: ... | tg = N.N t/s``
  for rates. It prints NO ``ggml_vulkan: Using device:`` and NO
  ``load_tensors: offloaded N/M layers`` line at the default verbosity.
* older builds print the ``ggml_*`` / ``load_tensors`` / ``llama_print_timings``
  forms those patterns were originally written for.

Only fixed labels and values from a closed vocabulary survive; the raw line is
never returned, so no prompt or completion text can leak through this path.
"""

from __future__ import annotations

import re
from pathlib import Path

# Every pattern tolerates the runtime's ``[seconds.millis.micros.nanos] LEVEL``
# prefix, which the earlier anchors (``^\s*ggml_...``) never matched.
_PREFIX = r"^(?:[0-9.]+\s+[IWED]\s+)?"

_BACKEND_RE = re.compile(_PREFIX + r"(?:ggml_)(cuda|vulkan|metal|cpu|sycl|hip|opencl|rpc|musa)\s*:", re.I | re.M)
_DEVICE_RE = re.compile(
    _PREFIX
    + r"ggml_(?:cuda|vulkan|metal|sycl|hip|opencl|rpc|musa)\s*:\s*Using device:\s*"
    r"((?:NVIDIA(?:\s+GeForce)?|AMD\s+Radeon|"
    r"Intel\s+(?:Arc|UHD|Iris)|Apple)\s+[A-Za-z0-9][A-Za-z0-9 ._-]{0,49})(?=\s*\(|$)",
    re.I | re.M,
)
# Current build: one line per layer whose placement had to be split.
_LAYER_DEVICE_RE = re.compile(
    _PREFIX + r"resolve_fused_ops:\s*layer\s+(\d+)\s+is assigned to device\s+"
    r"(Vulkan\d+|CUDA\d+|Metal\d*|SYCL\d*|HIP\d*|OpenCL\d*|MUSA\d*|CPU)\b",
    re.I | re.M,
)
_FA_DISABLED_RE = re.compile(
    _PREFIX + r"resolve_fused_ops:\s*Flash Attention over K/V rows not supported,\s*set to disabled",
    re.I | re.M,
)
_OFFLOAD_RE = re.compile(
    _PREFIX + r"load_tensors:\s*offloaded\s+(\d+)\s*/\s*(\d+)\s+layers?\s+to\s+GPU\b",
    re.I | re.M,
)
_LOAD_TIME_RE = re.compile(_PREFIX + r"llama_print_timings:\s*load time\s*=\s*(\d+(?:\.\d+)?)\s*ms\b", re.I | re.M)
_PROMPT_RATE_RE = re.compile(
    _PREFIX
    + r"(?:llama_print_timings|slot print_timing):.*?\bprompt eval time\s*=\s*[\d.]+\s*ms\b.*?"
    r"\b([\d.]+)\s+tokens per second\b",
    re.I | re.M,
)
_EVAL_RATE_RE = re.compile(
    _PREFIX
    + r"(?:llama_print_timings|slot print_timing):.*?(?<!prompt )\beval time\s*=\s*[\d.]+\s*ms\b.*?"
    r"\b([\d.]+)\s+tokens per second\b",
    re.I | re.M,
)
# Current build's per-slot generation rate line (``n_gen = N, tg = R t/s``).
_TG_RATE_RE = re.compile(_PREFIX + r"slot print_timing:.*?\btg\s*=\s*([\d.]+)\s*t/s\b", re.I | re.M)

_DEVICE_FAMILY = {
    "vulkan": "vulkan",
    "cuda": "cuda",
    "metal": "metal",
    "sycl": "sycl",
    "hip": "hip",
    "opencl": "opencl",
    "musa": "musa",
    "rpc": "rpc",
}


def _first_device_family(text: str) -> str | None:
    """Map the first GPU device token (``Vulkan0``) to a backend family."""
    match = _LAYER_DEVICE_RE.search(text)
    if match is None:
        return None
    device = match.group(2).lower()
    for prefix, family in _DEVICE_FAMILY.items():
        if device.startswith(prefix):
            return family
    return None


def summarize_llama_startup_output(output: str) -> str:
    """Return only fixed labels and values matching known server log formats."""
    fields: list[str] = []
    legacy_patterns = (
        ("backend", _BACKEND_RE),
        ("device", _DEVICE_RE),
        ("offloaded", _OFFLOAD_RE),
        ("load_ms", _LOAD_TIME_RE),
    )
    for label, pattern in legacy_patterns:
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

    # Current build: device placement comes from the per-layer assignment line
    # and there is no offload summary, so report the devices actually named
    # and how many distinct layers they were assigned.
    if not any(field.startswith("device=") for field in fields):
        placements = _LAYER_DEVICE_RE.findall(output)
        gpu_devices = sorted({device for _layer, device in placements if device.lower() != "cpu"})
        if gpu_devices:
            fields.append("device=" + gpu_devices[0])
            if len(gpu_devices) > 1:
                fields.append("devices=" + str(len(gpu_devices)))
            family = _first_device_family(output)
            if family is not None and not any(field.startswith("backend=") for field in fields):
                fields.append(f"backend={family}")
            layers = sorted({int(layer) for layer, device in placements if device.lower() != "cpu"})
            fields.append(f"gpu_layer_refs={len(layers)}")
        elif placements:
            fields.append("device=CPU")

    if _FA_DISABLED_RE.search(output):
        fields.append("fa=disabled")

    prompt_rate = _PROMPT_RATE_RE.search(output)
    if prompt_rate is not None:
        fields.append(f"prompt_eval_tok_s={prompt_rate.group(1)}")
    eval_rate = _EVAL_RATE_RE.search(output)
    if eval_rate is not None:
        fields.append(f"eval_tok_s={eval_rate.group(1)}")
    elif (tg_rate := _TG_RATE_RE.search(output)) is not None:
        fields.append(f"eval_tok_s={tg_rate.group(1)}")
    return " ".join(fields) if fields else "no allowlisted fields"


def summarize_llama_startup_log(path: Path) -> str:
    """Read runtime output but return no raw lines or unrecognized values."""
    try:
        output = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "no allowlisted fields"
    return summarize_llama_startup_output(output)
