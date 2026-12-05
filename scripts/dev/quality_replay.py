"""Dev-only 13g quality harness (NOT shipped, NOT in CI).

Runs the real service against an owned llama-server on an owned port. Modes:
noise: B warm x4/product + once/serial; variants: Q0-Q3 quality-only; probes:
known-error sentence/chunk/region x5. No dictated text is printed; generated
review copies stay under D:\\lausu-eval.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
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
    from voice_typer.server.translation import service as svc
    from voice_typer.server.translation.incremental import pack_units, split_units

    protected, spans = svc.protect_spans(original)
    chunks = pack_units(split_units(protected), max_tokens)
    return protected, [(chunk, ",".join(_MARKER.findall(chunk))) for chunk in chunks]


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
    return RuntimeServer.start(
        RuntimeSpec(
            name=spec.name,
            argv=argv,
            log_path=temp_root / ("serial.log" if serial else "product.log"),
            health_path=spec.health_path,
            log_tag=spec.log_tag,
        )
    )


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
        if ("after the line" in low or "after it reaches" in low) and (
            "no space" in low or "no room" in low
        ):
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality-only", action="store_true", help="required dev-mode gate")
    parser.add_argument(
        "--mode", choices=("noise", "variants", "probes", "variant-probes"), required=True
    )
    parser.add_argument("--root", type=Path, default=_REPORT_ROOT)
    parser.add_argument("--serial", action="store_true")
    parser.add_argument("--target", default="en")
    parser.add_argument("--item", default="", help="comma-separated item ids; default all")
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
        config.incremental_translation_enabled = False
        config.translation_target_language = args.target
        config.language = "ar"
        config.model_size = "quality-13g"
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
        else:
            lines.append(f"QUALITY_TEMP {temp_root}")
            lines.append(_variant_probes(service, items, args.target))
    except Exception as exc:
        exit_code = 2
        lines.append(f"QUALITY_FAILED: {type(exc).__name__}")
    finally:
        if runtime is not None:
            runtime.stop()
        _restore_config()
        if not args.keep_temp:
            shutil.rmtree(temp_root, ignore_errors=True)
    suffix = args.mode + ("-serial" if args.serial else "") + (f"-item{args.item}" if args.item else "")
    (_REPORT_ROOT / f"quality-13g-{suffix}.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    for line in lines:
        print(line)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
