"""Dev-only old/new Stage B launch verification (NOT shipped, NOT in CI).

Starts one owned llama-server at a time on an owned loopback port, records idle
RSS plus allowlisted numeric startup-log values, then compares serial and
parallel whole-request timings and output equivalence. Temp/config/log files
stay under D:\\lausu-build. Nothing is committed from this script.
"""

from __future__ import annotations

import argparse
import json
import os
import re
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
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_STARTUP_KEYS = ("kv", "ctx", "context", "slot", "parallel", "buffer", "mem", "vram", "gpu")


def _own_temp_dir() -> Path:
    _TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="parallel-verify-", dir=str(_TEMP_ROOT)))
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = str(root)
    os.environ["VOICE_TYPER_CONFIG_DIR"] = str(root)
    os.environ["HF_HUB_OFFLINE"] = "1"
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths

    _ORIGINAL_CONFIG_DIR = _paths._config_dir
    if hasattr(_ORIGINAL_CONFIG_DIR, "override"):
        _ORIGINAL_CONFIG_DIR.override(lambda: root)
    else:
        _paths._config_dir = lambda: root
    return root


def _restore_config() -> None:
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths

    if _ORIGINAL_CONFIG_DIR is None:
        return
    if hasattr(_ORIGINAL_CONFIG_DIR, "override"):
        _ORIGINAL_CONFIG_DIR.override(None)
    else:
        _paths._config_dir = _ORIGINAL_CONFIG_DIR
    _ORIGINAL_CONFIG_DIR = None


def _rss_mb(pid: int | None) -> int:
    if pid is None:
        return 0
    result = subprocess.run(
        ["tasklist", "/NH", "/FI", f"PID eq {pid}"],
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) >= 5 and fields[1] == str(pid):
            value = fields[4].replace(",", "").replace("K", "")
            if value.isdigit():
                return int(value) // 1024
    return 0


def _gpu_mem_nums() -> str:
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "UNAVAILABLE"
    nums = ",".join(_NUMBER.findall(result.stdout))
    return nums or "UNAVAILABLE"


def _startup_numbers(log_path: Path) -> list[str]:
    if not log_path.is_file():
        return []
    values: list[str] = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        lowered = line.lower()
        if any(key in lowered for key in _STARTUP_KEYS):
            nums = _NUMBER.findall(line)
            if nums:
                values.append(",".join(nums[:12]))
    return values[-12:]


def _rewrite_argv(argv: list[str], *, ctx: int, slots: int, kv_unified: bool) -> list[str]:
    cleaned: list[str] = []
    index = 0
    original = list(argv)
    while index < len(original):
        flag = original[index]
        if flag in {"--parallel", "-np", "--kv-unified-per-slot"} and index + 1 < len(original):
            index += 2
            continue
        if flag in {"--kv-unified", "-kvu", "--no-kv-unified", "-no-kvu"}:
            index += 1
            continue
        cleaned.append(flag)
        index += 1
    cleaned[cleaned.index("-c") + 1] = str(ctx)
    if slots > 1:
        cleaned.extend(["--parallel", str(slots)])
        if kv_unified:
            cleaned.extend(["--kv-unified", "--kv-unified-per-slot", str(ctx // slots)])
    return cleaned


def _prompt(text: str) -> str:
    from voice_typer.server.translation.prompt import build_user_prompt

    return build_user_prompt(text, "en", "", ())


def _post(base_url: str, prompt_text: str, alias: str) -> str:
    from urllib.request import Request, urlopen

    payload = {
        "model": alias,
        "messages": [
            {
                "role": "system",
                "content": "You are a translation engine. Output only the translation, never an explanation.",
            },
            {"role": "user", "content": prompt_text},
        ],
        "temperature": 0,
        "seed": 0,
        "cache_prompt": False,
        "reasoning_effort": "none",
        "chat_template_kwargs": {"enable_thinking": False},
        "max_tokens": 1024,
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
    return str(body["choices"][0]["message"]["content"])


def _batch(base_url: str, prompts: list[str], alias: str, workers: int) -> tuple[float, list[str]]:
    started = time.perf_counter()
    if workers == 1:
        results = [_post(base_url, prompt, alias) for prompt in prompts]
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(lambda prompt: _post(base_url, prompt, alias), prompts))
    return time.perf_counter() - started, results


def _groups(source: str) -> list[str]:
    from voice_typer.server.translation import service as svc
    from voice_typer.server.translation.chunking import output_input_token_budget, sentence_chunks_for_output_budget

    protected, _spans = svc.protect_spans(source)
    return sentence_chunks_for_output_budget(protected, output_input_token_budget(protected, "en"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("D:/lausu-eval/2-original.txt"))
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--slots", type=int, default=4)
    parser.add_argument("--ctx-slot", type=int, default=4096)
    parser.add_argument("--include-smaller", action="store_true")
    args = parser.parse_args(argv)

    from voice_typer.server.config import Config
    from voice_typer.server.translation import service as svc
    from voice_typer.server.tts.runtime_server import RuntimeServer, RuntimeSpec

    root = _own_temp_dir()
    source = args.source.read_text(encoding="utf-8-sig")
    groups = _groups(source)
    if len(groups) < 2:
        print("NO_GROUPS: source did not split into two groups")
        return 2
    two_groups = groups[:2]
    lines: list[str] = []
    outputs_by_variant: dict[str, dict[str, list[str]]] = {}
    exit_code = 0
    try:
        config = Config()
        config.translation_enabled = True
        base = svc.TranslationService(config)._spec()
        variants = [
            ("old_serial", 4096, 1, False),
            ("new_parallel", args.slots * args.ctx_slot, args.slots, True),
        ]
        if args.include_smaller:
            variants.extend(
                [
                    ("new_2slots", 2 * args.ctx_slot, 2, True),
                    ("new_3slots", 3 * args.ctx_slot, 3, True),
                ]
            )
        for name, ctx, slots, kv_unified in variants:
            spec = RuntimeSpec(
                name=base.name,
                argv=_rewrite_argv(base.argv, ctx=ctx, slots=slots, kv_unified=kv_unified),
                log_path=root / f"{name}.log",
                health_path=base.health_path,
                log_tag=base.log_tag,
            )
            runtime = RuntimeServer.start(spec)
            try:
                rss = _rss_mb(runtime.process.pid if runtime.process else None)
                nums = _startup_numbers(spec.log_path)
                lines.append(
                    f"LAUNCH name={name} ctx={ctx} slots={slots} "
                    f"rss_idle_mb={rss} gpu_mem_nums={_gpu_mem_nums()}"
                )
                for value in nums:
                    lines.append(f"STARTUP_NUMS name={name} values={value}")
                if name in {"old_serial", "new_parallel"}:
                    workers = 1 if name == "old_serial" else min(3, slots)
                    for label, prompt_groups in (("full", groups), ("two", two_groups)):
                        _batch(runtime.base_url, [_prompt(prompt_groups[0])], svc._ALIAS, 1)
                        for run in range(args.runs):
                            seconds, outputs = _batch(
                                runtime.base_url, [_prompt(group) for group in prompt_groups], svc._ALIAS, workers
                            )
                            outputs_by_variant.setdefault(name, {})[label] = outputs
                            (Path("D:/lausu-eval") / f"parallel-{name}-{label}.txt").write_text(
                                "\n\n".join(outputs), encoding="utf-8"
                            )
                            lines.append(
                                f"TIMING name={name} case={label} run={run + 1} seconds={seconds:.3f} "
                                f"groups={len(prompt_groups)} workers={workers} outputs={len(outputs)}"
                            )
            finally:
                runtime.stop()
        old_outputs = outputs_by_variant.get("old_serial", {})
        new_outputs = outputs_by_variant.get("new_parallel", {})
        for label in ("full", "two"):
            if label in old_outputs and label in new_outputs:
                same = old_outputs[label] == new_outputs[label]
                lines.append(
                    f"EQUIV case={label} identical={str(same).lower()} "
                    f"old_count={len(old_outputs[label])} new_count={len(new_outputs[label])}"
                )
    except Exception as exc:
        exit_code = 2
        lines.append(f"VERIFY_FAILED: {type(exc).__name__}")
    finally:
        _restore_config()
        shutil.rmtree(root, ignore_errors=True)
    out = Path("D:/lausu-eval/parallel-verify.txt")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for line in lines:
        print(line)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
