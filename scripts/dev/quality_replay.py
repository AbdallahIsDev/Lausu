"""Dev-only 13g quality harness (NOT shipped, NOT in CI).

Runs the real service against an owned llama-server on an owned port. Modes:
noise: B warm x4/product + once/serial; variants: Q0-Q3 quality-only; probes:
known-error sentence/chunk/region x5; production-faithful 13h modes:
fidelity, context-format and variants-p. No dictated text is printed;
generated review copies stay under D:\\lausu-eval.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

_TEMP_ROOT = Path("D:/lausu-build")
_REPORT_ROOT = Path("D:/lausu-eval")
_ORIGINAL_CONFIG_DIR: Any = None
_MARKER = re.compile(r"\u27e6VT\d+\u27e7")
_NEG_EN = ("not", "no", "never", "without", "unless", "if", "n't")
_NEG_AR = ("لا", "لم", "لن", "ليس", "بدون", "إلا", "إن", "إذا")


@dataclass
class Variant:
    name: str
    context: bool
    max_tokens: int


VARIANTS = [
    Variant("Q0", False, 512),
    Variant("Q1", True, 512),
    Variant("Q2", False, 1024),
    Variant("Q3", True, 1024),
]


@dataclass(frozen=True)
class ProductionVariant:
    """Engine construction seam. max_tokens=0 means the per-item output budget."""

    name: str
    min_tokens: int
    max_tokens: int
    context_mode: str = "none"


P_VARIANTS = [
    ProductionVariant("P0", 160, 512),
    ProductionVariant("P1", 320, 512),
    ProductionVariant("P2", 512, 0),
    ProductionVariant("P3", 160, 512, "source"),
]

CONTEXT_MODES = ("source", "translation", "both")


@dataclass
class ProductionRun:
    item: str
    variant: str
    text: str
    tail: str
    sources: list[str]
    answers: list[str]
    chunk_tokens: list[int]
    stop_seconds: float
    translate_seconds: float
    generated_tokens: int
    retries: int
    guard_hits: int
    flags: list[str]
    counters: dict[str, Any]
    echo_retries: int = 0


@dataclass
class RunStats:
    chunks: int = 0
    seconds: float = 0.0
    generated_tokens: int = 0
    flags: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Probe:
    item: str
    label: str
    first_sentence: int  # one-based, in the source sentence list
    last_sentence: int  # one-based, inclusive
    before: int
    after: int
    b_offset: int  # sentence offset in a normal whole-text B answer


PROBES = [
    Probe("1", "earlier_later", 5, 5, 4, 6, 1),
    Probe("1", "step_three", 8, 8, 7, 9, 1),
    Probe("2", "bad_good", 41, 42, 40, 43, 2),
    Probe("2", "grouping", 80, 82, 79, 83, 0),
]


def _own_temp_dir() -> Path:
    _TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="quality-13g-", dir=str(_TEMP_ROOT)))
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


def _old_argv(argv: list[str]) -> list[str]:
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
    cleaned[cleaned.index("-c") + 1] = "4096"
    # llama-server's default --parallel is "auto"; on this host that selects
    # four slots even after the product flags are removed. The old one-slot
    # baseline must pin both slot count and unified KV explicitly.
    cleaned.extend(["--parallel", "1", "--no-kv-unified"])
    return cleaned


def _launch_summary(argv: list[str]) -> str:
    """Render only launch flags and the context size; no paths or prompts."""
    out: list[str] = ["<runtime>"]
    index = 1
    valued = {
        "-m",
        "--port",
        "-c",
        "--parallel",
        "--kv-unified-per-slot",
        "--chat-template-file",
        "--alias",
        "-ngl",
        "-fa",
        "-s",
    }
    while index < len(argv):
        flag = argv[index]
        if flag in valued and index + 1 < len(argv):
            out.append(flag)
            out.append(argv[index + 1] if flag == "-c" else "<val>")
            index += 2
            continue
        out.append(flag)
        index += 1
    return " ".join(out)


def _runtime_pid(runtime: Any) -> int:
    process = getattr(runtime, "process", None)
    pid = getattr(process, "pid", 0)
    return int(pid) if isinstance(pid, int) else 0


def _log_runtime_pid(action: str, runtime: Any) -> None:
    print(f"RUNTIME_PID action={action} process=llama-server pid={_runtime_pid(runtime)}")


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _free_ram_gib() -> float:
    """Available physical RAM in GiB; 0.0 when the platform cannot report it."""
    if os.name != "nt":
        return 0.0
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(_MemoryStatus)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    except (AttributeError, OSError):
        return 0.0
    return status.ullAvailPhys / (1024**3)


def _top_processes() -> str:
    """Top five process NAMES and sizes only, never command lines."""
    command = (
        "Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 5 "
        "ProcessName, @{Name='MB';Expression={[math]::Round($_.WorkingSet64/1MB)}} | "
        "ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    return result.stdout.strip() or "unavailable"


def _ram_preflight(config: Any) -> float:
    """Required before every owned runtime start in this harness."""
    from voice_typer.server.translation import service as svc

    model_gib = svc.resolve_model_path(config).stat().st_size / (1024**3)
    free = _free_ram_gib()
    needed = model_gib + 1.0
    print(f"RAM_CHECK model_gib={model_gib:.2f} free_gib={free:.2f} needed_gib={needed:.2f}")
    if free and free < needed:
        print(f"RAM_UNVERIFIED top5={_top_processes()}")
        raise RuntimeError("RAM below model estimate plus 1 GiB")
    return free


def _sentences(text: str) -> list[str]:
    from voice_typer.server.translation.chunking import sentence_units

    return [part.strip() for part in sentence_units(text) if part.strip()]


def _sentence_delta(a: str, b: str) -> int:
    left, right = _sentences(a), _sentences(b)
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    return sum(
        max(len(left[i1:i2]), len(right[j1:j2]))
        for tag, i1, i2, j1, j2 in matcher.get_opcodes()
        if tag != "equal"
    )


def _digits(text: str) -> list[str]:
    return re.findall(r"\d+", _MARKER.sub("", text))


def _negatives(text: str) -> list[str]:
    lowered = text.lower()
    found = [marker for marker in _NEG_EN if re.search(rf"(?<!\w){re.escape(marker)}(?!\w)", lowered)]
    found.extend(marker for marker in _NEG_AR if marker in text)
    return sorted(found)


def _cache_key(variant: str, chunk: str) -> tuple[str, str, str]:
    """Variant + prompt version + exact source; variants can never mix."""
    from voice_typer.server.translation.service import _CHUNK_CONTEXT_PROMPT_VERSION

    return variant, _CHUNK_CONTEXT_PROMPT_VERSION, chunk


def _echo_detected(answer: str, source: str, translation: str) -> bool:
    from voice_typer.server.translation.service import _chunk_context_echoed

    return _chunk_context_echoed(answer, source, translation)


def _service_shell(config: Any, runtime: Any) -> Any:
    from voice_typer.server.translation import service as svc

    service = svc.TranslationService(config)
    service._runtime = runtime
    svc.get_service = lambda _cfg: service
    return service


def _b_run(config: Any, original: str, target: str) -> tuple[str, str]:
    from voice_typer.server.translation import service as svc

    return svc.translate_text_outcome(original, config, target, getattr(config, "language", ""))


def _chunks(original: str, max_tokens: int) -> tuple[str, list[tuple[str, str]]]:
    from voice_typer.server.translation.incremental import pack_units, split_units

    # 13h: use RAW chunks, exactly like the production engine. Pre-protecting
    # here made translate_chunk protect a second time and hid the preserve
    # suffix, which produced the false 14 -> 7 number failure in 13g.
    chunks = pack_units(split_units(original), max_tokens)
    return original, [(chunk, "") for chunk in chunks]


def _variant_run(
    service: Any,
    original: str,
    target: str,
    variant: Variant,
) -> tuple[str, RunStats, list[str]]:
    from voice_typer.server.translation import service as svc
    from voice_typer.server.translation.chunking import MAX_OUTPUT_TOKENS, output_input_token_budget
    from voice_typer.server.translation.incremental import join_translations

    output_budget = output_input_token_budget(original, target)
    safe_max = min(variant.max_tokens, MAX_OUTPUT_TOKENS, output_budget)
    _protected, chunks = _chunks(original, safe_max)
    answers: list[str] = []
    stats = RunStats(chunks=len(chunks))
    flags: list[str] = []
    cache: dict[tuple[str, str, str], str] = {}
    started = time.perf_counter()
    previous_source = ""
    previous_answer = ""
    for index, (chunk, _marker_list) in enumerate(chunks):
        context_source = previous_source if variant.context else ""
        context_translation = previous_answer if variant.context else ""
        key = _cache_key(variant.name, chunk)
        if key in cache:
            answer = cache[key]
        else:
            answer = service.translate_chunk(
                chunk,
                target,
                context_source=context_source,
                context_translation=context_translation,
                max_input_tokens=safe_max,
            )
            cache[key] = answer
            stats.generated_tokens += service.last_chunk_generated_tokens
            if service.last_chunk_generated_tokens >= MAX_OUTPUT_TOKENS:
                flags.append(f"chunk{index + 1}:length")
        if _echo_detected(answer, context_source, context_translation):
            flags.append(f"chunk{index + 1}:echo")
        if _MARKER.search(answer):
            flags.append(f"chunk{index + 1}:marker_leak")
        answers.append(answer)
        previous_source, previous_answer = chunk, answer
    stats.seconds = time.perf_counter() - started
    joined = join_translations([chunk for chunk, _markers in chunks], answers)
    return svc.restore_spans(joined, svc.protect_spans(original)[1]), stats, flags


def _start_runtime(config: Any, temp_root: Path, *, serial: bool) -> Any:
    from voice_typer.server.translation import service as svc
    from voice_typer.server.tts.runtime_server import RuntimeServer, RuntimeSpec

    spec = svc.TranslationService(config)._spec()
    argv = _old_argv(spec.argv) if serial else list(spec.argv)
    runtime = RuntimeServer.start(
        RuntimeSpec(
            name=spec.name,
            argv=argv,
            log_path=temp_root / ("serial.log" if serial else "product.log"),
            health_path=spec.health_path,
            log_tag=spec.log_tag,
        )
    )
    _log_runtime_pid("start", runtime)
    return runtime


def _quality_flags(original: str, answer: str, baselines: list[str]) -> list[str]:
    from voice_typer.server.translation.service import protect_spans

    flags: list[str] = []
    digits = Counter(_digits(answer))
    baseline_digits = [Counter(_digits(value)) for value in baselines]
    if baseline_digits and digits not in baseline_digits:
        flags.append("digits")

    negatives = tuple(_negatives(answer))
    baseline_negatives = [tuple(_negatives(value)) for value in baselines]
    if baseline_negatives and negatives not in baseline_negatives:
        flags.append("negation")

    ratios = [len(value) / max(1, len(original)) for value in baselines]
    ratio = len(answer) / max(1, len(original))
    if ratios and (ratio < min(ratios) - 0.15 or ratio > max(ratios) + 0.15):
        flags.append("length_ratio")

    spans = [value for _marker, value in protect_spans(original)[1]]
    if any(span and all(span in value for value in baselines) and span not in answer for span in spans):
        flags.append("protected_span")
    return flags


def _reading_candidates(answer: str, baselines: list[str]) -> list[int]:
    own = _sentences(answer)
    others = [_sentences(value) for value in baselines]
    return [
        index
        for index, sentence in enumerate(own, 1)
        if others and all(sentence not in value for value in others)
    ]


def _noise(config: Any, items: list[tuple[str, Path]], *, serial: bool) -> str:
    label = "serial" if serial else "product"
    lines: list[str] = []
    for item, path in items:
        original = path.read_text(encoding="utf-8-sig")
        outputs: list[str] = []
        outcomes: list[str] = []
        for run in range(1 if serial else 4):
            started = time.perf_counter()
            answer, outcome = _b_run(config, original, "en")
            outputs.append(answer)
            outcomes.append(outcome)
            (_REPORT_ROOT / f"noise-{label}-{item}-run{run}.txt").write_text(answer, encoding="utf-8")
            lines.append(
                f"NOISE_B item={item} launch={label} run={run} outcome={outcome} "
                f"seconds={time.perf_counter() - started:.3f}"
            )
        (_REPORT_ROOT / f"noise-{label}-{item}-all.txt").write_text("\n\n".join(outputs), encoding="utf-8")
        identical = sum(1 for i in range(len(outputs)) for j in range(i + 1, len(outputs)) if outputs[i] == outputs[j])
        deltas = [
            _sentence_delta(outputs[i], outputs[j])
            for i in range(len(outputs)) for j in range(i + 1, len(outputs))
        ]
        lines.append(
            f"NOISE_SUMMARY item={item} launch={label} runs={len(outputs)} outcomes={','.join(outcomes)} "
            f"identical_pairs={identical} sentence_deltas={','.join(str(value) for value in deltas)}"
        )
    return "\n".join(lines)


def _variants(service: Any, items: list[tuple[str, Path]], target: str) -> str:
    lines: list[str] = []
    for item, path in items:
        original = path.read_text(encoding="utf-8-sig")
        baselines = [
            (_REPORT_ROOT / f"noise-product-{item}-run{run}.txt").read_text(encoding="utf-8")
            for run in range(4)
            if (_REPORT_ROOT / f"noise-product-{item}-run{run}.txt").exists()
        ]
        for variant in VARIANTS:
            answer, stats, flags = _variant_run(service, original, target, variant)
            (_REPORT_ROOT / f"variant-{variant.name}-{item}.txt").write_text(answer, encoding="utf-8")
            flags.extend(_quality_flags(original, answer, baselines))
            candidates = _reading_candidates(answer, baselines)
            reading_lines = [
                f"S{index}: {sentence}"
                for index, sentence in enumerate(_sentences(answer), 1)
                if index in candidates
            ]
            (_REPORT_ROOT / f"variant-reading-{variant.name}-{item}.txt").write_text(
                "\n".join(reading_lines),
                encoding="utf-8",
            )
            lines.append(
                f"VARIANT item={item} name={variant.name} chunks={stats.chunks} seconds={stats.seconds:.3f} "
                f"tok_s={stats.generated_tokens / stats.seconds if stats.seconds else 0:.1f} "
                f"reading={len(candidates)} flags={','.join(flags) if flags else 'none'}"
            )
    return "\n".join(lines)


def _probe_flag(label: str, answer: str) -> str:
    low = answer.lower()
    if label == "earlier_later":
        if "earlier" in low or "leave it early" in low or "advance" in low:
            return "correct"
        if "delay" in low or "postpone" in low or "later" in low:
            return "error"
    elif label == "step_three":
        if "line after" in low and "empty" in low:
            return "error"
        reaches = re.search(r"after .{0,30}reaches step three", low)
        if reaches and ("no space" in low or "no room" in low):
            return "correct"
    elif label == "bad_good":
        if "bad" in low or "poor" in low:
            return "correct"
        if "good" in low:
            return "error"
    elif label == "grouping":
        if "group testing" in low or "group test" in low:
            return "error"
        if "grouping" in low:
            return "correct"
    return "unclear"


def _probes(service: Any, config: Any, items: list[tuple[str, Path]], target: str) -> str:
    lines: list[str] = []
    paths = dict(items)
    for probe in PROBES:
        if probe.item not in paths:
            continue
        original = paths[probe.item].read_text(encoding="utf-8-sig")
        source_sentences = _sentences(original)
        _protected, chunks = _chunks(original, 512)
        anchor = source_sentences[probe.first_sentence - 1].strip()
        chunk_index = next(
            (index for index, (chunk, _markers) in enumerate(chunks) if anchor and anchor in chunk),
            None,
        )
        if chunk_index is None:
            lines.append(f"PROBE item={probe.item} label={probe.label} status=chunk_not_found")
            continue
        chunk_text = chunks[chunk_index][0]
        target_text = " ".join(source_sentences[probe.first_sentence - 1 : probe.last_sentence])
        before_text = (
            source_sentences[probe.before - 1]
            if 0 < probe.before <= len(source_sentences)
            else "<none>"
        )
        after_text = (
            source_sentences[probe.after - 1]
            if 0 < probe.after <= len(source_sentences)
            else "<none>"
        )
        lines.append(
            f"PROBE item={probe.item} label={probe.label} source_sentences="
            f"{probe.first_sentence}-{probe.last_sentence} chunk={chunk_index + 1} "
            f"before={probe.before} after={probe.after}"
        )
        (_REPORT_ROOT / f"probe-{probe.item}-{probe.label}-context.txt").write_text(
            f"BEFORE: {before_text}\nTARGET: {target_text}\nAFTER: {after_text}\nCHUNK: {chunk_text}\n",
            encoding="utf-8",
        )
        settings = {"sentence": target_text, "chunk": chunk_text}
        for setting, text in settings.items():
            counts = {"error": 0, "correct": 0, "unclear": 0}
            for run in range(5):
                answer = service.translate_chunk(text, target)
                (_REPORT_ROOT / f"probe-{probe.item}-{probe.label}-{setting}-run{run}.txt").write_text(
                    answer, encoding="utf-8"
                )
                counts[_probe_flag(probe.label, answer)] += 1
            lines.append(
                f"PROBE_RESULT item={probe.item} label={probe.label} setting={setting} "
                f"error={counts['error']} correct={counts['correct']} unclear={counts['unclear']}"
            )
        counts = {"error": 0, "correct": 0, "unclear": 0}
        for run in range(5):
            whole, outcome = _b_run(config, original, target)
            region = _sentences(whole)[
                probe.first_sentence - 1 + probe.b_offset : probe.last_sentence + probe.b_offset
            ]
            answer = " ".join(region)
            (_REPORT_ROOT / f"probe-{probe.item}-{probe.label}-whole-run{run}.txt").write_text(
                answer, encoding="utf-8"
            )
            if outcome != "translated":
                counts["unclear"] += 1
                continue
            counts[_probe_flag(probe.label, answer)] += 1
        lines.append(
            f"PROBE_RESULT item={probe.item} label={probe.label} setting=whole "
            f"error={counts['error']} correct={counts['correct']} unclear={counts['unclear']}"
        )
    return "\n".join(lines)


def _variant_probes(service: Any, items: list[tuple[str, Path]], target: str) -> str:
    from voice_typer.server.translation.chunking import MAX_OUTPUT_TOKENS, output_input_token_budget

    lines: list[str] = []
    paths = dict(items)
    for probe in PROBES:
        if probe.item != "2":
            continue
        original = paths[probe.item].read_text(encoding="utf-8-sig")
        source_sentences = _sentences(original)
        anchor = source_sentences[probe.first_sentence - 1].strip()
        safe_max = min(output_input_token_budget(original, target), MAX_OUTPUT_TOKENS)
        for variant in VARIANTS:
            _protected, chunks = _chunks(original, min(variant.max_tokens, safe_max))
            chunk_index = next(
                (index for index, (chunk, _markers) in enumerate(chunks) if anchor and anchor in chunk),
                None,
            )
            if chunk_index is None:
                lines.append(
                    f"VARIANT_PROBE label={probe.label} variant={variant.name} status=chunk_not_found"
                )
                continue
            if variant.context and chunk_index:
                previous_chunk = chunks[chunk_index - 1][0]
                previous_answer = service.translate_chunk(
                    previous_chunk, target, max_input_tokens=min(variant.max_tokens, safe_max)
                )
            else:
                previous_answer = ""
            context_source = chunks[chunk_index - 1][0] if variant.context and chunk_index else ""
            counts = {"error": 0, "correct": 0, "unclear": 0}
            for run in range(5):
                answer = service.translate_chunk(
                    chunks[chunk_index][0],
                    target,
                    context_source=context_source,
                    context_translation=previous_answer,
                    max_input_tokens=min(variant.max_tokens, safe_max),
                )
                (_REPORT_ROOT / f"variant-probe-{probe.label}-{variant.name}-run{run}.txt").write_text(
                    answer, encoding="utf-8"
                )
                counts[_probe_flag(probe.label, answer)] += 1
            lines.append(
                f"VARIANT_PROBE label={probe.label} variant={variant.name} chunk={chunk_index + 1} "
                f"error={counts['error']} correct={counts['correct']} unclear={counts['unclear']}"
            )
    return "\n".join(lines)


def _simple_app(config: Any) -> Any:
    class _App:
        pass

    app = _App()
    app.config = config  # type: ignore[attr-defined]
    return app


def _replay_step() -> Any:
    import voice_typer.server.dictation_pipeline.translation_steps as steps

    # The owned runtime is already live through the harness's service shell;
    # the shared lifecycle's cached-service probe would not see it and would
    # make the real stop step return the source unchanged. Dev seam only.
    steps._lifecycle.ensure_translation_loaded = lambda _config, timeout_s=45.0: True

    class _Step(steps._TranslationStepMixin):
        pass

    return _Step()


def _variant_max(original: str, target: str, variant: ProductionVariant) -> int:
    if variant.max_tokens:
        return variant.max_tokens
    from voice_typer.server.translation.chunking import MAX_OUTPUT_TOKENS, output_input_token_budget

    return max(512, min(output_input_token_budget(original, target), MAX_OUTPUT_TOKENS))


def _snapshot_plan(
    original: str, wpm: int, snapshot_s: float, stability_s: float
) -> list[tuple[str, float]]:
    words = original.split()
    per_snapshot = max(1, round(wpm / 60 * snapshot_s))
    plan: list[tuple[str, float]] = []
    for index in range(0, len(words), per_snapshot):
        last_reveal = index + per_snapshot
        plan.append(
            (
                " ".join(words[:last_reveal]),
                index / per_snapshot * snapshot_s,
            )
        )
    hold = int(stability_s / snapshot_s) + 2
    for extra in range(1, hold + 1):
        plan.append((original, (len(words) / per_snapshot + extra) * snapshot_s))
    return plan


def _drain(engine: Any, *, timeout_s: float = 180.0) -> int:
    """Virtual-clock barrier: wait for every queued speculative job to settle."""
    deadline = time.monotonic() + timeout_s
    while True:
        with engine._lock:
            outstanding = [job for job in engine._jobs.values() if not job.done.is_set()]
        if not outstanding:
            return 0
        if time.monotonic() >= deadline:
            raise TimeoutError("replay barrier timed out")
        time.sleep(0.005)


def _context_pair(
    mode: str, previous_source: str, previous_answer: str
) -> tuple[str, str]:
    if mode == "source":
        return previous_source, ""
    if mode == "translation":
        return "", previous_answer
    if mode == "both":
        return previous_source, previous_answer
    return "", ""


def _make_production_engine(
    config: Any,
    service: Any,
    original: str,
    target: str,
    variant: ProductionVariant,
    *,
    clock: Any,
    guard: list[int],
    generated: list[int],
    retries: list[int],
    stability_s: float,
) -> Any:
    from voice_typer.server.translation import service as svc
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    state = {"source": "", "answer": ""}

    def _chunk(text: str, cancel_event: Any) -> str:
        source, translation = _context_pair(
            variant.context_mode, state["source"], state["answer"]
        )
        try:
            answer = service.translate_chunk(
                text,
                target,
                cancel_event=cancel_event,
                context_source=source,
                context_translation=translation,
            )
        except svc.TranslationError as exc:
            if "guard" in str(exc):
                guard[0] += 1
            raise
        generated[0] += service.last_chunk_generated_tokens
        retries[0] += service.last_chunk_retries
        state["source"] = text
        state["answer"] = answer
        return answer

    def _remaining_s(chunk: str) -> float:
        rate = getattr(service, "last_gen_tok_s", None)
        if not isinstance(rate, (int, float)) or rate <= 0:
            return 0.0
        from voice_typer.server.translation.chunking import estimate_tokens

        return float(estimate_tokens(chunk)) / float(rate)

    from voice_typer.server.translation.incremental_session import _runtime_key

    return IncrementalTranslationEngine(
        translate_fn=_chunk,
        target=target,
        runtime_key=_runtime_key(config),
        glossary=str(getattr(config, "translation_glossary", "") or ""),
        stability_s=stability_s,
        clock=clock,
        min_chunk_tokens=variant.min_tokens,
        max_chunk_tokens=_variant_max(original, target, variant),
        remaining_s_fn=_remaining_s,
        path="plugin",
    )


def _engine_chunks(engine: Any) -> tuple[list[str], list[str], list[int]]:
    from voice_typer.server.translation.chunking import estimate_tokens

    sources = list(dict.fromkeys(engine._sources.values()))
    answers: list[str] = []
    tokens: list[int] = []
    for source in sources:
        key = engine._key_for(source)
        answers.append(engine._cache.get(key, ""))
        tokens.append(engine._tokens.get(key, estimate_tokens(source)))
    return sources, answers, tokens


def _write_production_files(
    item: str, variant: str, run: ProductionRun, baselines: list[str]
) -> None:
    (_REPORT_ROOT / f"quality-13h-prod-{variant}-{item}.txt").write_text(
        run.text, encoding="utf-8"
    )
    lines: list[str] = []
    total = 0
    for index, (_source, answer) in enumerate(zip(run.sources, run.answers, strict=False)):
        if index:
            lines.append(f"--- SEAM {index} ---")
        lines.append(f"CHUNK {index + 1} tokens={run.chunk_tokens[index] if index < len(run.chunk_tokens) else 0}")
        sentences = _sentences(answer)
        for offset, sentence in enumerate(sentences, 1):
            lines.append(f"S{total + offset}: {sentence}")
        total += len(sentences)
    (_REPORT_ROOT / f"quality-13h-seams-{variant}-{item}.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    candidates = _reading_candidates(run.text, baselines)
    review = [
        f"S{index}: {sentence}"
        for index, sentence in enumerate(_sentences(run.text), 1)
        if index in candidates
    ]
    (_REPORT_ROOT / f"quality-13h-flags-{variant}-{item}.txt").write_text(
        "\n".join(review) + "\n", encoding="utf-8"
    )


def _run_virtual(
    config: Any,
    service: Any,
    original: str,
    item: str,
    target: str,
    variant: ProductionVariant,
    baselines: list[str],
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> ProductionRun:
    from voice_typer.server.translation.incremental_session import ENGINE_ATTR

    clock = [0.0]
    guard = [0]
    generated = [0]
    retries = [0]
    engine = _make_production_engine(
        config,
        service,
        original,
        target,
        variant,
        clock=lambda: clock[0],
        guard=guard,
        generated=generated,
        retries=retries,
        stability_s=stability_s,
    )
    translate_started = time.perf_counter()
    for snapshot, now in _snapshot_plan(original, wpm, snapshot_s, stability_s):
        clock[0] = now
        engine.observe(snapshot, now=now)
        _drain(engine)
    translate_seconds = time.perf_counter() - translate_started

    app = _simple_app(config)
    setattr(app, ENGINE_ATTR, engine)
    step = _replay_step()
    step._app = app
    stop_started = time.perf_counter()
    final = step._translate(original)
    stop_seconds = time.perf_counter() - stop_started

    sources, answers, tokens = _engine_chunks(engine)
    matched, _translations = engine._reusable_prefix(original)
    tail = original[len("".join(matched)) :]
    flags = []
    if guard[0]:
        flags.append(f"guard:{guard[0]}")
    flags.extend(_quality_flags(original, final, baselines))
    run = ProductionRun(
        item=item,
        variant=variant.name,
        text=final,
        tail=tail,
        sources=sources,
        answers=answers,
        chunk_tokens=tokens,
        stop_seconds=stop_seconds,
        translate_seconds=translate_seconds,
        generated_tokens=generated[0],
        retries=retries[0],
        guard_hits=guard[0],
        flags=flags,
        counters={
            "chunks": engine._counters.chunks,
            "reused": engine._counters.reused,
            "fallback": engine._counters.fallback,
            "fail_reason": engine._counters.fail_reason,
            "fail_chunk": engine._counters.fail_chunk,
            "pre_stop_tokens": engine._counters.pre_stop_tokens,
            "queued": engine._counters.queued,
            "discarded": engine._counters.discarded,
            "qdepth": engine._counters.queued_at_stop,
            "inflight": engine._counters.inflight_at_stop,
        },
    )
    _write_production_files(item, variant.name, run, baselines)
    return run


def _run_realtime_capture(
    config: Any,
    service: Any,
    original: str,
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> tuple[list[str], list[str], dict[str, Any]]:
    from voice_typer.server.translation.incremental_session import (
        ENGINE_ATTR,
        start_for_dictation,
    )

    config.incremental_translation_enabled = True
    app = _simple_app(config)
    engine = start_for_dictation(app)
    if engine is None:
        raise RuntimeError("REPLAY_ENGINE_MISSING")
    for snapshot, _now in _snapshot_plan(original, wpm, snapshot_s, stability_s):
        engine.observe(snapshot)
        time.sleep(snapshot_s)
    step = _replay_step()
    step._app = app
    step._translate(original)
    sources, answers, tokens = _engine_chunks(engine)
    counters = {
        "chunks": engine._counters.chunks,
        "reused": engine._counters.reused,
        "pre_stop_tokens": engine._counters.pre_stop_tokens,
        "fallback": engine._counters.fallback,
        "fail_reason": engine._counters.fail_reason,
        "token_sizes": tokens,
        "engine_attr": getattr(app, ENGINE_ATTR, None) is not None,
    }
    return sources, answers, counters


def _run_realtime_p(
    config: Any,
    service: Any,
    original: str,
    item: str,
    target: str,
    variant: ProductionVariant,
    baselines: list[str],
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> ProductionRun:
    from voice_typer.server.translation.incremental_session import ENGINE_ATTR

    guard = [0]
    generated = [0]
    retries = [0]
    engine = _make_production_engine(
        config,
        service,
        original,
        target,
        variant,
        clock=time.monotonic,
        guard=guard,
        generated=generated,
        retries=retries,
        stability_s=stability_s,
    )
    replay_started = time.perf_counter()
    for snapshot, _now in _snapshot_plan(original, wpm, snapshot_s, stability_s):
        engine.observe(snapshot)
        time.sleep(snapshot_s)
    replay_seconds = time.perf_counter() - replay_started
    app = _simple_app(config)
    setattr(app, ENGINE_ATTR, engine)
    step = _replay_step()
    step._app = app
    stop_started = time.perf_counter()
    final = step._translate(original)
    stop_seconds = time.perf_counter() - stop_started

    sources, answers, tokens = _engine_chunks(engine)
    matched, _translations = engine._reusable_prefix(original)
    tail = original[len("".join(matched)) :]
    flags: list[str] = []
    if guard[0]:
        flags.append(f"guard:{guard[0]}")
    flags.extend(_quality_flags(original, final, baselines))
    counters = engine.counters()
    run = ProductionRun(
        item=item,
        variant=variant.name,
        text=final,
        tail=tail,
        sources=sources,
        answers=answers,
        chunk_tokens=tokens,
        stop_seconds=stop_seconds,
        translate_seconds=replay_seconds,
        generated_tokens=generated[0],
        retries=retries[0],
        guard_hits=guard[0],
        flags=flags,
        counters={
            "chunks": counters.chunks,
            "reused": counters.reused,
            "pre_stop_tokens": counters.pre_stop_tokens,
            "queued": counters.queued,
            "discarded": counters.discarded,
            "reused_tokens": counters.reused_tokens,
            "discarded_tokens": counters.discarded_tokens,
            "qdepth": counters.queued_at_stop,
            "inflight": counters.inflight_at_stop,
            "fallback": counters.fallback,
            "fail_reason": counters.fail_reason,
            "fail_chunk": counters.fail_chunk,
        },
    )
    _write_production_files(item, f"realtime-{variant.name}", run, baselines)
    return run


def _realtime_p(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> str:
    variant = ProductionVariant("P2", 512, 0)
    lines: list[str] = []
    for item, path in items:
        original = path.read_text(encoding="utf-8-sig")
        run = _run_realtime_p(
            config,
            service,
            original,
            item,
            target,
            variant,
            _read_baselines(item),
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        lines.append(
            f"REALTIME_P item={item} variant={variant.name} chunks={len(run.sources)} "
            f"replay_s={run.translate_seconds:.1f} stop_s={run.stop_seconds:.3f} "
            f"est_delivery_s={1.65 + run.stop_seconds:.3f} "
            f"guard={run.guard_hits} flags={','.join(run.flags) if run.flags else 'none'} "
            f"qdepth={run.counters['qdepth']} inflight={run.counters['inflight']} "
            f"reused={run.counters['reused']} discarded={run.counters['discarded']} "
            f"reused_tokens={run.counters['reused_tokens']} "
            f"discarded_tokens={run.counters['discarded_tokens']} "
            f"pre_stop_tokens={run.counters['pre_stop_tokens']} "
            f"fallback={run.counters['fallback']} fail_reason={run.counters['fail_reason']}"
        )
    (_REPORT_ROOT / "quality-13h-realtime.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return "\n".join(lines)


def _read_baselines(item: str) -> list[str]:
    return [
        (_REPORT_ROOT / f"noise-product-{item}-run{run}.txt").read_text(encoding="utf-8")
        for run in range(4)
        if (_REPORT_ROOT / f"noise-product-{item}-run{run}.txt").exists()
    ]


def _fidelity(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> str:
    paths = dict(items)
    lines: list[str] = []
    virtual: dict[str, ProductionRun] = {}
    for item, path in items:
        original = path.read_text(encoding="utf-8-sig")
        virtual[item] = _run_virtual(
            config,
            service,
            original,
            item,
            target,
            P_VARIANTS[0],
            _read_baselines(item),
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        lines.append(
            f"VIRTUAL item={item} chunks={len(virtual[item].sources)} "
            f"tokens={','.join(str(value) for value in virtual[item].chunk_tokens)}"
        )
    if "1" in paths:
        original = paths["1"].read_text(encoding="utf-8-sig")
        real_sources, _real_answers, real_counters = _run_realtime_capture(
            config,
            service,
            original,
            target,
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        match = real_sources == virtual["1"].sources
        lines.append(
            f"FIDELITY item=1 realtime_chunks={len(real_sources)} virtual_chunks="
            f"{len(virtual['1'].sources)} byte_identical={match} "
            f"realtime_reused={real_counters['reused']} "
            f"realtime_pre_stop_tokens={real_counters['pre_stop_tokens']}"
        )
    else:
        lines.append("FIDELITY item=1 source=missing")
    if "2" in paths:
        lines.append(
            f"FIDELITY item=2 virtual_chunks={len(virtual['2'].sources)} "
            "reference_chunks=10 count_match="
            f"{len(virtual['2'].sources) == 10} byte_identical=UNVERIFIED"
        )
    (_REPORT_ROOT / "quality-13h-fidelity.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return "\n".join(lines)


def _context_formats(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> str:
    from voice_typer.server.translation import service as svc

    lines: list[str] = []
    totals = {mode: 0 for mode in CONTEXT_MODES}
    for item, path in items:
        original = path.read_text(encoding="utf-8-sig")
        run = _run_virtual(
            config,
            service,
            original,
            item,
            target,
            P_VARIANTS[0],
            _read_baselines(item),
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        lines.append(
            f"P0_RUN item={item} chunks={len(run.sources)} reused={run.counters['reused']} "
            f"fallback={run.counters['fallback']} fail_reason={run.counters['fail_reason']} "
            f"guard={run.guard_hits}"
        )
        for mode in CONTEXT_MODES:
            echo = 0
            guard = 0
            failures = 0
            requests = 0
            for index in range(1, len(run.sources)):
                source, translation = _context_pair(
                    mode, run.sources[index - 1], run.answers[index - 1]
                )
                service.last_chunk_retries = 0
                try:
                    service.translate_chunk(
                        run.sources[index],
                        target,
                        context_source=source,
                        context_translation=translation,
                    )
                except svc.TranslationError as exc:
                    failures += 1
                    if "guard" in str(exc):
                        guard += 1
                echo += service.last_chunk_retries
                requests += 1
            totals[mode] += echo
            lines.append(
                f"CONTEXT_FORMAT item={item} mode={mode} requests={requests} "
                f"echo_retries={echo} guard_hits={guard} failures={failures}"
            )
    chosen = next((mode for mode in CONTEXT_MODES if totals[mode] == 0), "none")
    lines.append("CONTEXT_CHOSEN mode=" + chosen)
    (_REPORT_ROOT / "quality-13h-context-format.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return "\n".join(lines)


def _retest_probes(
    config: Any,
    service: Any,
    run: ProductionRun,
    items: list[tuple[str, Path]],
    target: str,
    variant: ProductionVariant,
) -> list[str]:
    from voice_typer.server.translation import service as svc

    paths = dict(items)
    lines: list[str] = []
    for probe in PROBES:
        if probe.item not in paths or probe.item != run.item:
            continue
        original = paths[probe.item].read_text(encoding="utf-8-sig")
        anchor = _sentences(original)[probe.first_sentence - 1].strip()
        chunk_index = next(
            (
                index
                for index, source in enumerate(run.sources)
                if anchor and anchor in source
            ),
            None,
        )
        composition = "chunk"
        if chunk_index is None:
            # A sentence can stay in the stop tail. That tail is still a real
            # production composition, but it goes through translate_text_outcome,
            # not translate_chunk.
            if anchor and anchor in run.tail:
                composition = "tail"
                source_text = run.tail
            else:
                lines.append(
                    f"PROBE_P item={probe.item} variant={variant.name} label={probe.label} status=chunk_not_found"
                )
                continue
        else:
            source_text = run.sources[chunk_index]
            source, translation = _context_pair(
                variant.context_mode,
                run.sources[chunk_index - 1] if chunk_index else "",
                run.answers[chunk_index - 1] if chunk_index else "",
            )
        counts = {"error": 0, "correct": 0, "unclear": 0}
        for attempt in range(5):
            try:
                if composition == "chunk":
                    answer = service.translate_chunk(
                        source_text,
                        target,
                        context_source=source,
                        context_translation=translation,
                    )
                else:
                    answer, outcome = svc.translate_text_outcome(
                        source_text,
                        config,
                        target,
                        str(getattr(config, "language", "") or ""),
                    )
                    if outcome != "translated":
                        counts["unclear"] += 1
                        continue
            except svc.TranslationError:
                counts["unclear"] += 1
                continue
            (_REPORT_ROOT / f"quality-13h-probe-{probe.label}-{variant.name}-run{attempt}.txt").write_text(
                answer, encoding="utf-8"
            )
            counts[_probe_flag(probe.label, answer)] += 1
        location = f"chunk={chunk_index + 1}" if composition == "chunk" else "tail=stop"
        lines.append(
            f"PROBE_P item={probe.item} variant={variant.name} label={probe.label} "
            f"{location} error={counts['error']} correct={counts['correct']} "
            f"unclear={counts['unclear']}"
        )
    return lines


def _variants_p(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
    context_mode: str,
) -> str:
    variants = [
        ProductionVariant(
            variant.name,
            variant.min_tokens,
            variant.max_tokens,
            context_mode if variant.name == "P3" else variant.context_mode,
        )
        for variant in P_VARIANTS
    ]
    lines: list[str] = []
    for variant in variants:
        for item, path in items:
            original = path.read_text(encoding="utf-8-sig")
            run = _run_virtual(
                config,
                service,
                original,
                item,
                target,
                variant,
                _read_baselines(item),
                wpm=wpm,
                snapshot_s=snapshot_s,
                stability_s=stability_s,
            )
            lines.append(
                f"VARIANT_P item={item} name={variant.name} context={variant.context_mode} "
                f"chunks={len(run.sources)} tokens={','.join(str(value) for value in run.chunk_tokens)} "
                f"stop_s={run.stop_seconds:.3f} translate_s={run.translate_seconds:.3f} "
                f"tok_s={run.generated_tokens / run.translate_seconds if run.translate_seconds else 0:.1f} "
                f"guard={run.guard_hits} retries={run.retries} flags={','.join(run.flags) if run.flags else 'none'} "
                f"fallback={run.counters['fallback']} fail_reason={run.counters['fail_reason']} "
                f"reused={run.counters['reused']} qdepth={run.counters['qdepth']} "
                f"inflight={run.counters['inflight']}"
            )
            lines.extend(_retest_probes(config, service, run, items, target, variant))
    (_REPORT_ROOT / "quality-13h-variants.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return "\n".join(lines)


_TEST_GLOSSARY = "\n".join(
    (
        "البلجن => plugin",
        "بلجن => plugin",
        "الجريد => grid",
        "جريد => grid",
        "جريد اتنين في اتنين => 2-by-2 grid",
        "الكاردز => cards",
        "كاردز => cards",
        "البوتنز => buttons",
        "بوتنز => buttons",
        "المودال => modal",
        "مودال => modal",
        "البوپ أب => pop-up",
        "التوجل => toggle",
        "الهوتكي => hotkey",
        "الكاش => cache",
        "الإعداد => setting",
        "الفرع => branch",
        "الكوميت => commit",
        "الشريط الجانبي => sidebar",
        "التبويب => tab",
        "القائمة المنسدلة => dropdown",
    )
)


def _item3_counts(text: str) -> dict[str, str]:
    low = text.lower()
    plugin = "error" if "english version" in low else ("correct" if "plugin" in low else "unclear")
    grid = (
        "error"
        if "two different grids" in low or "two grids" in low
        else (
            "correct"
            if "2-by-2 grid" in low or "two by two grid" in low or "grid two" in low
            else "unclear"
        )
    )
    remove = (
        "error"
        if "moved aside" in low or "moved down" in low
        else (
            "correct"
            if any(
                phrase in low
                for phrase in (
                    "remove the cards",
                    "remove all the cards",
                    "cards could all be removed",
                    "cards could be removed",
                    "cards can be removed",
                )
            )
            else "unclear"
        )
    )
    return {"plugin": plugin, "grid": grid, "remove": remove}


def _count_line(label: str, texts: list[str]) -> str:
    counts = {key: 0 for key in ("correct", "error", "unclear")}
    for text in texts:
        for verdict in _item3_counts(text).values():
            counts[verdict] += 1
    return f"{label} correct={counts['correct']} error={counts['error']} unclear={counts['unclear']}"


def _item3(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> str:
    paths = dict(items)
    if "3" not in paths:
        return "ITEM3_MISSING"
    original = paths["3"].read_text(encoding="utf-8-sig")
    lines: list[str] = []

    b_outputs: list[str] = []
    for run in range(5):
        answer, outcome = _b_run(config, original, target)
        b_outputs.append(answer)
        (_REPORT_ROOT / f"noise-product-3-run{run}.txt").write_text(answer, encoding="utf-8")
        verdicts = " ".join(f"{key}={value}" for key, value in _item3_counts(answer).items())
        lines.append(f"B_RUN run={run} outcome={outcome} {verdicts}")
    deltas = [
        _sentence_delta(b_outputs[i], b_outputs[j])
        for i in range(len(b_outputs)) for j in range(i + 1, len(b_outputs))
    ]
    lines.append("B_NOISE sentence_deltas=" + ",".join(str(value) for value in deltas))
    lines.append(_count_line("B_TOTAL", b_outputs))

    variant = ProductionVariant("P2", 512, 0)
    p2_outputs: list[str] = []
    for run in range(3):
        replay = _run_virtual(
            config,
            service,
            original,
            "3",
            target,
            variant,
            b_outputs,
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        p2_outputs.append(replay.text)
        (_REPORT_ROOT / f"quality-13i-prod-P2-3-run{run}.txt").write_text(replay.text, encoding="utf-8")
        lines.append(
            f"P2_RUN run={run} chunks={len(replay.sources)} "
            f"tokens={','.join(str(value) for value in replay.chunk_tokens)} "
            f"reused_tokens={replay.counters['pre_stop_tokens']} guard={replay.guard_hits} "
            f"fallback={replay.counters['fallback']} fail_reason={replay.counters['fail_reason']} "
            + " ".join(f"{k}={v}" for k, v in _item3_counts(replay.text).items())
        )
    lines.append(_count_line("P2_TOTAL", p2_outputs))

    previous_glossary = service.glossary
    service.glossary = _TEST_GLOSSARY
    try:
        glossary_outputs: list[str] = []
        for run in range(5):
            answer, outcome = _b_run(config, original, target)
            glossary_outputs.append(answer)
            (_REPORT_ROOT / f"glossary-product-3-run{run}.txt").write_text(answer, encoding="utf-8")
            verdicts = " ".join(f"{key}={value}" for key, value in _item3_counts(answer).items())
            lines.append(f"GLOSSARY_RUN run={run} outcome={outcome} {verdicts}")
        lines.append(_count_line("GLOSSARY_TOTAL", glossary_outputs))
    finally:
        service.glossary = previous_glossary

    (_REPORT_ROOT / "quality-13i-item3.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "\n".join(lines)


def _item3_glossary(
    config: Any,
    service: Any,
    items: list[tuple[str, Path]],
    target: str,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
) -> str:
    from voice_typer.server.translation.chunking import estimate_tokens

    paths = dict(items)
    if "3" not in paths:
        return "ITEM3_MISSING"
    original = paths["3"].read_text(encoding="utf-8-sig")
    lines = [
        f"GLOSSARY_TERMS count={len(_TEST_GLOSSARY.splitlines())} "
        f"tokens={estimate_tokens(_TEST_GLOSSARY)}"
    ]
    previous_glossary = service.glossary
    service.glossary = _TEST_GLOSSARY
    try:
        b_outputs: list[str] = []
        for run in range(3):
            answer, outcome = _b_run(config, original, target)
            b_outputs.append(answer)
            (_REPORT_ROOT / f"quality-13j-item3-glossary-B-run{run}.txt").write_text(
                answer, encoding="utf-8"
            )
            verdicts = " ".join(f"{key}={value}" for key, value in _item3_counts(answer).items())
            lines.append(f"B_GLOSSARY_RUN run={run} outcome={outcome} {verdicts}")
        lines.append(_count_line("B_GLOSSARY_TOTAL", b_outputs))

        variant = ProductionVariant("P2", 512, 0)
        p2_outputs: list[str] = []
        for run in range(3):
            replay = _run_virtual(
                config,
                service,
                original,
                "3",
                target,
                variant,
                b_outputs,
                wpm=wpm,
                snapshot_s=snapshot_s,
                stability_s=stability_s,
            )
            p2_outputs.append(replay.text)
            (_REPORT_ROOT / f"quality-13j-item3-glossary-P2-run{run}.txt").write_text(
                replay.text, encoding="utf-8"
            )
            lines.append(
                f"P2_GLOSSARY_RUN run={run} chunks={len(replay.sources)} "
                f"tokens={','.join(str(value) for value in replay.chunk_tokens)} "
                f"reused_tokens={replay.counters['pre_stop_tokens']} guard={replay.guard_hits} "
                f"fallback={replay.counters['fallback']} fail_reason={replay.counters['fail_reason']} "
                + " ".join(f"{k}={v}" for k, v in _item3_counts(replay.text).items())
            )
        lines.append(_count_line("P2_GLOSSARY_TOTAL", p2_outputs))
    finally:
        service.glossary = previous_glossary

    (_REPORT_ROOT / "quality-13j-item3-glossary.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return "\n".join(lines)


def _glossary_holdout(config: Any, service: Any, target: str) -> str:
    from voice_typer.server.translation.chunking import estimate_tokens

    lines: list[str] = []
    lines.append(f"GLOSSARY_TERMS count={len(_TEST_GLOSSARY.splitlines())} tokens={estimate_tokens(_TEST_GLOSSARY)}")
    previous = service.glossary
    try:
        for path in sorted(_REPORT_ROOT.glob("heldout-*.txt")):
            text = path.read_text(encoding="utf-8-sig")
            name = path.stem.removeprefix("heldout-")
            for label, glossary in (("base", ""), ("glossary", _TEST_GLOSSARY)):
                service.glossary = glossary
                times: list[float] = []
                for run in range(3):
                    started = time.perf_counter()
                    answer, outcome = _b_run(config, text, target)
                    times.append(time.perf_counter() - started)
                    (_REPORT_ROOT / f"heldout-{name}-{label}-run{run}.txt").write_text(answer, encoding="utf-8")
                    lines.append(
                        f"HELDOUT text={name} mode={label} run={run} outcome={outcome} seconds={times[-1]:.3f}"
                    )
                lines.append(
                    f"HELDOUT_SUMMARY text={name} mode={label} mean_seconds="
                    f"{sum(times) / len(times):.3f}"
                )
    finally:
        service.glossary = previous
    (_REPORT_ROOT / "quality-13j-glossary-holdout.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality-only", action="store_true", help="required dev-mode gate")
    parser.add_argument(
        "--mode",
        choices=(
            "noise",
            "variants",
            "probes",
            "variant-probes",
            "fidelity",
            "context-format",
            "variants-p",
            "realtime-p",
            "item3",
            "item3-glossary",
            "glossary-holdout",
        ),
        required=True,
    )
    parser.add_argument("--root", type=Path, default=_REPORT_ROOT)
    parser.add_argument("--serial", action="store_true")
    parser.add_argument("--target", default="en")
    parser.add_argument("--item", default="", help="comma-separated item ids; default all")
    parser.add_argument("--wpm", type=int, default=100)
    parser.add_argument("--snapshot-s", type=float, default=1.0)
    parser.add_argument("--stability-s", type=float, default=6.0)
    parser.add_argument("--context-mode", choices=CONTEXT_MODES, default="source")
    parser.add_argument("--keep-temp", action="store_true", help="keep owned runtime log under D:\\lausu-build")
    args = parser.parse_args(argv)
    if not args.quality_only:
        print("REFUSED: dev harness requires --quality-only")
        return 2

    from voice_typer.server.config import Config

    temp_root = _own_temp_dir()
    runtime: Any = None
    service: Any = None
    lines: list[str] = []
    exit_code = 0
    try:
        config = Config()
        config.translation_enabled = True
        # 13h/13i virtual modes build the engine directly; the real stop step
        # re-checks this key and drops the prefix when it is false.
        config.incremental_translation_enabled = args.mode in {
            "fidelity",
            "context-format",
            "variants-p",
            "realtime-p",
            "item3",
            "item3-glossary",
        }
        config.translation_target_language = args.target
        config.language = "ar"
        config.model_size = "quality-13g"
        _ram_preflight(config)
        runtime = _start_runtime(temp_root=temp_root, config=config, serial=args.serial)
        service = _service_shell(config, runtime)
        selected = {part.strip() for part in args.item.split(",") if part.strip()}
        items = [
            (path.stem.split("-")[0], path)
            for path in args.root.glob("*-original.txt")
            if path.stem[0].isdigit() and (not selected or path.stem.split("-")[0] in selected)
        ]
        items.sort()
        if args.mode == "noise":
            lines.append(f"QUALITY_TEMP {temp_root}")
            lines.append("QUALITY_LAUNCH " + _launch_summary(runtime.spec.argv))
            lines.append(_noise(config, items, serial=args.serial))
        elif args.mode == "variants":
            lines.append(_variants(service, items, args.target))
        elif args.mode == "probes":
            lines.append(f"QUALITY_TEMP {temp_root}")
            lines.append(_probes(service, config, items, args.target))
        elif args.mode == "variant-probes":
            lines.append(f"QUALITY_TEMP {temp_root}")
            lines.append(_variant_probes(service, items, args.target))
        else:
            lines.append(f"QUALITY_TEMP {temp_root}")
            lines.append("QUALITY_LAUNCH " + _launch_summary(runtime.spec.argv))
            common = {
                "wpm": args.wpm,
                "snapshot_s": args.snapshot_s,
                "stability_s": args.stability_s,
            }
            if args.mode == "fidelity":
                lines.append(_fidelity(config, service, items, args.target, **common))
            elif args.mode == "context-format":
                lines.append(_context_formats(config, service, items, args.target, **common))
            elif args.mode == "realtime-p":
                lines.append(_realtime_p(config, service, items, args.target, **common))
            elif args.mode == "item3":
                lines.append(_item3(config, service, items, args.target, **common))
            elif args.mode == "item3-glossary":
                lines.append(_item3_glossary(config, service, items, args.target, **common))
            elif args.mode == "glossary-holdout":
                lines.append(_glossary_holdout(config, service, args.target))
            else:
                lines.append(
                    _variants_p(
                        config,
                        service,
                        items,
                        args.target,
                        context_mode=args.context_mode,
                        **common,
                    )
                )
    except Exception as exc:
        exit_code = 2
        lines.append(f"QUALITY_FAILED: {type(exc).__name__}")
    finally:
        if runtime is not None:
            runtime.stop()
            _log_runtime_pid("stop", runtime)
        _restore_config()
        if not args.keep_temp:
            shutil.rmtree(temp_root, ignore_errors=True)
    suffix = args.mode + ("-serial" if args.serial else "") + (f"-item{args.item}" if args.item else "")
    prefix = (
        "quality-13h"
        if args.mode in {
            "fidelity",
            "context-format",
            "variants-p",
            "realtime-p",
            "item3",
            "item3-glossary",
            "glossary-holdout",
        }
        else "quality-13g"
    )
    (_REPORT_ROOT / f"{prefix}-{suffix}.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    for line in lines:
        print(line)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
