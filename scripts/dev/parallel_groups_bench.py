"""Dev-only parallel translation-slot benchmark (NOT shipped, NOT in CI).

Measures one owned llama-server process with unified KV cache and a fixed slot
count. It never writes into real user data: temp/config/log files live under
``D:\\lausu-build``, the port is chosen by the OS, and cleanup stops only the
process this script started.

The product path still serializes requests through TranslationService._lock.
This benchmark measures the SERVER's capacity so a product change can be
justified only by a >=25% speedup with no output-cap or memory regression.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

_TEMP_ROOT = Path("D:/lausu-build")
_ORIGINAL_CONFIG_DIR: Any = None

# Synthetic, short, no protected spans. Printed output is metrics only.
_AR_FIXTURES = [
    "الطقس جميل اليوم في الحديقة العامة.",
    "اجتمع الفريق صباحا لمراجعة الخطة الجديدة.",
    "قرأت الكتاب الطويل في وقت قصير.",
    "القطط تلعب في الغرفة quando يفتح الباب.",
    "سافرنا إلى المدينة القديمة لزيارة المتحف.",
    "كتبت رسالة موجزة إلى الزملاء قبل الاجتماع.",
]
_EN_FIXTURES = [
    "The weather is pleasant in the public garden today.",
    "The team met in the morning to review the new plan.",
    "I read the long book in a surprisingly short time.",
    "The cats play in the room when the door opens.",
    "We travelled to the old city to visit the museum.",
    "I wrote a short message to my colleagues before the meeting.",
]


def _own_temp_dir() -> Path:
    """Own temp/config dir on D:, so nothing touches real user data."""
    _TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="parallel-bench-", dir=str(_TEMP_ROOT)))
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = str(root)
    os.environ["VOICE_TYPER_CONFIG_DIR"] = str(root)
    os.environ["HF_HUB_OFFLINE"] = "1"
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths

    current = _paths._config_dir
    _ORIGINAL_CONFIG_DIR = current
    if hasattr(current, "override"):
        current.override(lambda: root)
    else:
        _paths._config_dir = lambda: root
    return root


def _restore_config() -> None:
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths

    if _ORIGINAL_CONFIG_DIR is None:
        return
    current = _paths._config_dir
    if hasattr(current, "override"):
        current.override(None)
    else:
        _paths._config_dir = _ORIGINAL_CONFIG_DIR
    _ORIGINAL_CONFIG_DIR = None


def _remaining_pids() -> list[str]:
    """Report (name, PID) pairs; stop nothing and print no command lines."""
    remaining: list[str] = []
    for name in ("llama-server.exe", "lausu-tauri.exe"):
        try:
            result = subprocess.run(
                ["tasklist", "/NH", "/FI", f"IMAGENAME eq {name}"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        for line in result.stdout.splitlines():
            fields = line.split()
            if len(fields) >= 2 and fields[1].isdigit():
                remaining.append(f"{name}:{fields[1]}")
    return remaining


def _slot_argv(spec: Any, n_parallel: int, ctx_slot: int) -> list[str]:
    """Rewrite the product argv for unified-KV slots; return the fixed argv."""
    original = list(spec.argv)
    if "-c" not in original:
        raise ValueError("product launch argv has no -c context flag")
    argv: list[str] = []
    index = 0
    while index < len(original):
        flag = original[index]
        if flag in {"--parallel", "-np", "--kv-unified-per-slot"} and index + 1 < len(original):
            index += 2
            continue
        if flag in {"--kv-unified", "-kvu", "--no-kv-unified", "-no-kvu"}:
            index += 1
            continue
        argv.append(flag)
        index += 1
    context_index = argv.index("-c") + 1
    argv[context_index] = str(n_parallel * ctx_slot)
    # --parallel is the supported name in this bundled llama-server; -np is
    # the short alias. Both set n_slots, which must equal the bench ceiling.
    argv.extend(["--parallel", str(n_parallel), "--kv-unified", "--kv-unified-per-slot", str(ctx_slot)])
    return argv


def _post(base_url: str, prompt: str, alias: str) -> tuple[int, str]:
    """One chat request. Returns (answer chars, finish_reason), never text."""
    from urllib.request import Request, urlopen

    # Same request shape as service._complete_locked (round 13e): changing
    # cache_prompt or max_tokens here would flatter the parallel result.
    from voice_typer.server.translation.chunking import MAX_OUTPUT_TOKENS

    payload = {
        "model": alias,
        "messages": [
            {
                "role": "system",
                "content": "You are a translation engine. Output only the translation, never an explanation.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "seed": 0,
        "cache_prompt": False,
        "reasoning_effort": "none",
        "chat_template_kwargs": {"enable_thinking": False},
        "max_tokens": MAX_OUTPUT_TOKENS,
        "stream": False,
    }
    request = Request(
        f"{base_url}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=120) as response:  # noqa: S310 - loopback
        body = json.load(response)
    choice = body["choices"][0]
    return len(str(choice.get("message", {}).get("content", ""))), str(choice.get("finish_reason") or "none")


def _rss_mb(pid: int | None) -> int:
    """Working set in MB from tasklist, or 0 when the PID is unavailable."""
    if pid is None:
        return 0
    try:
        result = subprocess.run(
            ["tasklist", "/NH", "/FI", f"PID eq {pid}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 5 and fields[1] == str(pid):
            value = fields[4].replace(",", "").replace("K", "")
            if value.isdigit():
                return int(value) // 1024
    return 0


def _batch(prompts: list[str], base_url: str, alias: str, workers: int) -> tuple[float, list[tuple[int, str]]]:
    started = time.perf_counter()
    if workers == 1:
        results = [_post(base_url, prompt, alias) for prompt in prompts]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda prompt: _post(base_url, prompt, alias), prompts))
    return time.perf_counter() - started, results


def benchmark(
    runtime: Any, alias: str, fixtures: list[str], max_workers: int, rounds: int
) -> dict[str, Any]:
    """Warm once, then take the median of N rounds at each concurrency."""
    from statistics import median

    from voice_typer.server.translation.prompt import build_user_prompt

    prompts = [build_user_prompt(text, "en", "", ()) for text in fixtures]
    _batch(prompts[:1], runtime.base_url, alias, 1)
    rows: dict[str, Any] = {}
    samples: dict[int, list[float]] = {}
    totals: dict[int, tuple[int, int]] = {}
    for workers in range(1, max_workers + 1):
        samples[workers] = []
        capped = 0
        empty = 0
        for _round in range(rounds):
            seconds, results = _batch(prompts, runtime.base_url, alias, workers)
            samples[workers].append(seconds)
            capped += sum(1 for _chars, finish in results if finish == "length")
            empty += sum(1 for chars, _finish in results if chars == 0)
        totals[workers] = (capped, empty)
    base_seconds = median(samples[1])
    for workers in range(1, max_workers + 1):
        mid = median(samples[workers])
        rows[str(workers)] = {
            "seconds": round(mid, 3),
            "best": round(min(samples[workers]), 3),
            "speedup": round(base_seconds / mid, 3) if mid else 0.0,
            "capped": totals[workers][0],
            "empty": totals[workers][1],
        }
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-parallel", type=int, default=4, help="target slot count (default: 4)")
    parser.add_argument("--ctx-slot", type=int, default=4096, help="context per slot (default: 4096)")
    parser.add_argument("--max-workers", type=int, default=3, help="highest client concurrency (default: 3)")
    parser.add_argument("--rounds", type=int, default=3, help="median rounds per level (default: 3)")
    args = parser.parse_args(argv)
    if args.n_parallel < 1 or args.ctx_slot < 1 or args.max_workers < 1 or args.rounds < 1:
        print("BAD_ARGS: all counts must be positive")
        return 2
    if args.max_workers > args.n_parallel:
        print("BAD_ARGS: max-workers cannot exceed n-parallel")
        return 2

    from voice_typer.server.config import Config
    from voice_typer.server.translation import service as svc
    from voice_typer.server.tts.runtime_server import RuntimeServer, RuntimeSpec

    own = _own_temp_dir()
    runtime: Any = None
    exit_code = 0
    try:
        config = Config()
        config.translation_enabled = True
        service = svc.TranslationService(config)
        product_spec = service._spec()
        product_flags = [
            flag
            for flag in ("--parallel", "-np", "--kv-unified", "--kv-unified-per-slot")
            if flag in product_spec.argv
        ]
        spec = RuntimeSpec(
            name=product_spec.name,
            argv=_slot_argv(product_spec, args.n_parallel, args.ctx_slot),
            log_path=product_spec.log_path,
            health_path=product_spec.health_path,
            log_tag=product_spec.log_tag,
        )
        print(
            f"LAUNCH product_ctx={product_spec.argv[product_spec.argv.index('-c') + 1]} "
            f"product_parallel_flags={','.join(product_flags) or 'none'} "
            f"bench_ctx={args.n_parallel * args.ctx_slot} slots={args.n_parallel} "
            f"per_slot={args.ctx_slot} kv_unified=true port=owned"
        )
        runtime = RuntimeServer.start(spec)
        print(f"SERVER pid={runtime.process.pid if runtime.process else 0} startup_s={runtime.startup_s:.2f}")
        for label, fixtures in (("ar", _AR_FIXTURES), ("en", _EN_FIXTURES)):
            rows = benchmark(runtime, svc._ALIAS, fixtures, args.max_workers, args.rounds)
            rss = _rss_mb(runtime.process.pid if runtime.process else None)
            for workers, row in rows.items():
                print(
                    f"RESULT lang={label} workers={workers} median_s={row['seconds']:.3f} "
                    f"best_s={row['best']:.3f} speedup={row['speedup']:.3f} "
                    f"capped={row['capped']} empty={row['empty']} rss_mb={rss}"
                )
        best = max(rows[str(workers)]["speedup"] for workers in range(2, args.max_workers + 1))
        print(f"DECISION best_speedup={best:.3f} threshold=1.250 product_change={'YES' if best >= 1.25 else 'NO'}")
    except Exception as exc:
        exit_code = 2
        print(f"BENCH_FAILED: {type(exc).__name__}")
    finally:
        if runtime is not None:
            runtime.stop()
        _restore_config()
        shutil.rmtree(own, ignore_errors=True)
        remaining = _remaining_pids()
    if remaining:
        print("LEFTOVER_PIDS: " + ", ".join(remaining))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
