"""Dev-only replay harness for incremental translation (NOT shipped, NOT in CI).

Inputs are pairs in ``D:\\lausu-eval``: ``<n>-original.txt`` and ``<n>-final.txt``.
Nothing here writes into the repository. The report goes to
``D:\\lausu-eval\\report.md`` and may contain text; the chat summary contains
only numbers.

Semantics (from dictation_stages.py:82-93 and storage_step.py:46-55):

* "original" is the Stage A text captured before translation, and is stored
  only when the model changed it (ADR-0030);
* "final" is the post-pipeline text (translation plus cleanup, punctuation and
  any opted-in LLM polish). A vs B/C therefore also differs by those later
  stages. B is the fair baseline, not A.

The replay uses the COMPLETED original, not the platform's live drafts. A real
browser may revise a draft in ways this cannot show.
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
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_PAIR = re.compile(r"^(?P<id>\d+)-original\.txt$")
_TEMP_ROOT = Path("D:/lausu-build")
_ORIGINAL_CONFIG_DIR: Any = None

TranslateOutcome = Callable[[str, Any, str, str], tuple[str, str]]
TranslateChunk = Callable[[str, str], str]


def _read_input(path: Path) -> str:
    """BOM-tolerant UTF-8 input; never echoes a bad byte sequence."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"BAD_ENCODING: {path.name} is not UTF-8; nothing was invented.") from exc


def _own_temp_dir() -> Path:
    """Own temp/config dir on D:, so the tool never writes into real user data."""
    _TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="replay-eval-", dir=str(_TEMP_ROOT)))
    for name in ("TMPDIR", "TEMP", "TMP"):
        os.environ[name] = str(root)
    os.environ["VOICE_TYPER_CONFIG_DIR"] = str(root)
    os.environ["HF_HUB_OFFLINE"] = "1"
    # SEC-005 rejects a D: path under Path.home(), so env alone falls back to
    # real APPDATA. The in-process override (_paths.py:61) is the sanctioned
    # seam used by tests; it redirects every file this run creates.
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths

    current = _paths._config_dir
    _ORIGINAL_CONFIG_DIR = current
    if hasattr(current, "override"):
        current.override(lambda: root)
    else:
        # A test fixture may have rebound it to a plain callable.
        _paths._config_dir = lambda: root
    return root


def _remaining_pids(names: tuple[str, ...] = ("lausu-tauri.exe", "llama-server.exe")) -> list[str]:
    """List (name, PID) pairs still alive; stop nothing and log no command lines."""
    remaining: list[str] = []
    for name in names:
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


def _cleanup(own_dir: Path) -> list[str]:
    """Stop only the runtime this process owns, then remove only its own dir."""
    global _ORIGINAL_CONFIG_DIR
    from voice_typer.server import _paths
    from voice_typer.server.translation import service as svc

    try:
        svc.shutdown()
    finally:
        current = _paths._config_dir
        if _ORIGINAL_CONFIG_DIR is not None:
            if hasattr(current, "override"):
                current.override(None)
            else:
                _paths._config_dir = _ORIGINAL_CONFIG_DIR
            _ORIGINAL_CONFIG_DIR = None
        shutil.rmtree(own_dir, ignore_errors=True)
    return _remaining_pids()


@dataclass
class VariantResult:
    text: str
    seconds: float
    calls: int = 0
    chunks: int = 0
    reused: int = 0
    translated_at_stop: int = 0
    pre_stop_tokens: int = 0
    stop_wait_s: float = 0.0
    fallback: str = "none"


@dataclass
class ItemReport:
    item: str
    b_seconds: float = 0.0
    b_repeat_seconds: float = 0.0
    b_stable: bool = False
    b_calls: int = 0
    c_seconds: float = 0.0
    c_chunks: int = 0
    c_reused: int = 0
    c_translated_at_stop: int = 0
    c_pre_stop_tokens: int = 0
    c_stop_wait_s: float = 0.0
    c_fallback: str = "none"
    changed_sentences: int = 0
    seams: list[int] = field(default_factory=list)
    quality_b: dict[str, int] = field(default_factory=dict)
    quality_c: dict[str, int] = field(default_factory=dict)
    note: str = ""


def _sentences(text: str) -> list[str]:
    from voice_typer.server.translation.chunking import sentence_units

    return [part.strip() for part in sentence_units(text) if part.strip()]


def run_b(
    original: str,
    config: Any,
    target: str,
    spoken: str,
    translate: TranslateOutcome | None = None,
) -> VariantResult:
    """The CURRENT normal path, timed. One request for the whole text."""
    from voice_typer.server.translation import service as svc

    fn = translate or (
        lambda text, cfg, tgt, src: svc.translate_text_outcome(text, cfg, tgt, src)
    )
    started = time.perf_counter()
    text, outcome = fn(original, config, target, spoken)
    return VariantResult(text, time.perf_counter() - started, calls=1 if outcome == "translated" else 0)


def run_c(
    original: str,
    config: Any,
    target: str,
    spoken: str,
    *,
    wpm: int = 100,
    snapshot_s: float = 1.0,
    stability_s: float = 6.0,
    chunk_fn: TranslateChunk | None = None,
    tail_fn: TranslateOutcome | None = None,
) -> VariantResult:
    """Replay the source at a realistic pace, then measure STOP-TIME work only."""
    from voice_typer.server.translation import service as svc
    from voice_typer.server.translation.incremental import IncrementalTranslationEngine

    def _chunk(text: str, _target: str) -> str:
        return svc.get_service(config).translate_chunk(text, _target)

    def _tail(text: str, cfg: Any, tgt: str, src: str) -> tuple[str, str]:
        return svc.translate_text_outcome(text, cfg, tgt, src)

    engine = IncrementalTranslationEngine(
        translate_fn=chunk_fn or _chunk,
        target=target,
        runtime_key=f"{getattr(config, 'translation_model', '')}:{getattr(config, 'translation_gpu_enabled', True)}",
        glossary=str(getattr(config, "translation_glossary", "") or ""),
        stability_s=stability_s,
        path="plugin",
    )
    words_per_snapshot = max(1, round(wpm / 60 * snapshot_s))
    words = original.split()
    # Snapshot timestamps are injected; the engine's in-flight wait still uses
    # the real clock, so stop_wait_s stays an honest measurement.
    last_reveal = len(words)
    for index in range(0, len(words), words_per_snapshot):
        last_reveal = index + words_per_snapshot
        reveal = " ".join(words[:last_reveal])
        engine.observe(reveal, now=index / words_per_snapshot * snapshot_s)
    # Hold the completed draft: a real plugin polls it again after the user
    # stops adding words, which is what lets a sentence clear the stability
    # window. Without these sightings the replay would always be inert.
    hold = int(stability_s / snapshot_s) + 2
    for extra in range(1, hold + 1):
        engine.observe(original, now=(len(words) / words_per_snapshot + extra) * snapshot_s)

    started = time.perf_counter()
    result = engine.finalize(original)
    if result is None:
        final, outcome = (tail_fn or _tail)(original, config, target, spoken)
        counters = engine.counters()
        return VariantResult(
            final,
            time.perf_counter() - started,
            calls=1 if outcome == "translated" else 0,
            pre_stop_tokens=counters.pre_stop_tokens,
            stop_wait_s=counters.stop_wait_s,
            fallback=counters.fallback,
        )
    tail, outcome = (tail_fn or _tail)(result.tail_source, config, target, spoken)
    from voice_typer.server.translation.chunking import boundary_separator

    sep = boundary_separator(result.prefix_source, result.tail_source)
    final = result.prefix_translation + sep + tail
    counters = engine.counters()
    return VariantResult(
        final,
        time.perf_counter() - started,
        calls=1 if outcome == "translated" else 0,
        chunks=counters.chunks,
        reused=counters.reused,
        translated_at_stop=counters.translated_at_stop,
        pre_stop_tokens=counters.pre_stop_tokens,
        stop_wait_s=counters.stop_wait_s,
        fallback=counters.fallback,
    )


def compare(b: str, c: str) -> tuple[int, list[int]]:
    """Mechanical seam view: changed sentences and boundary indices."""
    b_sent, c_sent = _sentences(b), _sentences(c)
    changed = [i for i, (x, y) in enumerate(zip(b_sent, c_sent, strict=False)) if x != y]
    seams = [i for i in changed if 0 < i < min(len(b_sent), len(c_sent))]
    return abs(len(b_sent) - len(c_sent)) + len(changed), seams


def estimated_delivery(translation_s: float) -> float:
    """1.5 s platform + translation + 0.15 s paste. An ESTIMATE, not a measurement."""
    return 1.5 + translation_s + 0.15


def discover(root: Path) -> list[tuple[str, Path, Path]]:
    pairs = []
    for path in sorted(root.glob("*-original.txt")):
        match = _PAIR.match(path.name)
        if not match:
            continue
        final = root / f"{match.group('id')}-final.txt"
        if final.is_file():
            pairs.append((match.group("id"), path, final))
    return pairs


def evaluate(
    root: Path,
    *,
    wpm: int,
    snapshot_s: float,
    stability_s: float,
    target: str = "en",
    spoken: str = "",
) -> str:
    from voice_typer.server.config import Config

    config = Config()
    # The dev tool deliberately exercises the feature; the shipped default
    # stays OFF. No owner config file is read (config dir is redirected above).
    config.translation_enabled = True
    config.translation_target_language = target
    config.language = spoken
    lines = [
        "# Incremental translation replay",
        "",
        "Inputs: completed originals from History. The replay cannot show live "
        "draft revisions. B is the fair baseline; A may be from an older prompt/model.",
        "",
        "| item | B s | B2 s | stable | C stop s | est. B | est. C | chunks |\n"
        " reused | wait s | fallback | changed | seams |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |",
    ]
    reports: list[ItemReport] = []
    for item, original_path, final_path in discover(root):
        original = _read_input(original_path)
        stored_final = _read_input(final_path)
        b1 = run_b(original, config, target, spoken)
        b2 = run_b(original, config, target, spoken)
        c = run_c(
            original,
            config,
            target,
            spoken,
            wpm=wpm,
            snapshot_s=snapshot_s,
            stability_s=stability_s,
        )
        changed, seams = compare(b1.text, c.text)
        row = ItemReport(
            item=item,
            b_seconds=b1.seconds,
            b_repeat_seconds=b2.seconds,
            b_stable=b1.text == b2.text,
            b_calls=b1.calls,
            c_seconds=c.seconds,
            c_chunks=c.chunks,
            c_reused=c.reused,
            c_translated_at_stop=c.translated_at_stop,
            c_pre_stop_tokens=c.pre_stop_tokens,
            c_stop_wait_s=c.stop_wait_s,
            c_fallback=c.fallback,
            changed_sentences=changed,
            seams=seams,
            note=f"A chars={len(stored_final)} B chars={len(b1.text)} C chars={len(c.text)}",
        )
        reports.append(row)
        lines.append(
            f"| {item} | {b1.seconds:.2f} | {b2.seconds:.2f} | {row.b_stable} | "
            f"{c.seconds:.2f} | {estimated_delivery(b1.seconds):.2f} | "
            f"{estimated_delivery(c.seconds):.2f} | {c.chunks} | {c.reused} | "
            f"{c.stop_wait_s:.2f} | {c.fallback} | {changed} | {len(seams)} |"
        )
    lines.extend(
        [
            "",
            "Quality scores (meaning, omissions, terminology, fluency, protected spans) "
            "and the seam-by-seam judgement are a HUMAN/agent review step; this script "
            "reports only the mechanical differences above.",
            "",
            json.dumps([asdict(r) for r in reports], ensure_ascii=False, indent=2),
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("D:/lausu-eval"))
    parser.add_argument("--wpm", type=int, default=100)
    parser.add_argument("--snapshot-s", type=float, default=1.0)
    parser.add_argument("--stability-s", type=float, default=6.0)
    parser.add_argument("--target", default="en", help="translation target code (default: en)")
    parser.add_argument("--spoken", default="", help="pinned spoken code, or empty for auto-detect")
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        print(f"NO INPUTS: {args.root} does not exist; nothing was invented.")
        return 2
    pairs = discover(args.root)
    if not pairs:
        print(f"NO INPUTS: no <n>-original.txt / <n>-final.txt pairs in {args.root}.")
        return 2
    own = _own_temp_dir()
    exit_code = 0
    message = ""
    try:
        report = evaluate(
            args.root,
            wpm=args.wpm,
            snapshot_s=args.snapshot_s,
            stability_s=args.stability_s,
            target=args.target,
            spoken=args.spoken,
        )
        out = args.root / "report.md"
        out.write_text(report, encoding="utf-8")
        message = f"wrote {out} ({len(pairs)} items)"
    except ValueError as exc:
        exit_code = 2
        message = str(exc)
    finally:
        remaining = _cleanup(own)
    if message:
        print(message)
    if remaining:
        print("LEFTOVER_PIDS: " + ", ".join(remaining))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
