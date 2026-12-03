from __future__ import annotations

import logging
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from voice_typer.server.translation import service
from voice_typer.server.translation.runtime_diagnostics import (
    summarize_llama_startup_output,
)
from voice_typer.server.tts.runtime_server import RuntimeSpec


def test_startup_summary_keeps_only_allowlisted_device_backend_and_timings() -> None:
    output = "\n".join(
        [
            "ggml_vulkan: Using device: NVIDIA GeForce RTX 4080 (RADV device metadata)",
            "load_tensors: offloaded 21/25 layers to GPU",
            "llama_print_timings: load time = 1834.11 ms",
            "llama_print_timings: prompt eval time = 291.31 ms / 32 tokens (109.89 tokens per second)",
            "llama_print_timings: eval time = 712.42 ms / 73 runs (102.43 tokens per second)",
            'slot update: "prompt": "private test fixture content"',
            "prompt body: ggml_cuda: Using device: NVIDIA GeForce RTX 4090",
            "prompt body: load_tensors: offloaded 99/99 layers to GPU",
        ]
    )

    summary = summarize_llama_startup_output(output)

    assert summary == (
        "backend=vulkan device=NVIDIA GeForce RTX 4080 offloaded=21/25 "
        "load_ms=1834.11 prompt_eval_tok_s=109.89 eval_tok_s=102.43"
    )
    assert "private test fixture content" not in summary


def test_current_build_startup_lines_are_recognised() -> None:
    """Real shapes from the shipped runtime (2026-12-03 log), text stripped.

    This build prints NO ``ggml_vulkan: Using device:`` and NO
    ``load_tensors: offloaded`` line at its default verbosity, so the old
    allowlist produced "no allowlisted fields" on every start.
    """
    output = "\n".join(
        [
            "0.00.465.468 I cmn  common_param: common_params_print_info: verbosity = 3",
            "0.00.484.893 I srv    load_model: loading model 'X.gguf'",
            "0.03.437.722 W resolve_fused_ops: layer 3 is assigned to device Vulkan0 "
            "but Flash Attention over K/V rows is assigned to device CPU (usually due to missing support)",
            "0.03.437.728 W resolve_fused_ops: Flash Attention over K/V rows not supported, set to disabled",
            "0.03.616.596 I srv  server_run_i: model loaded",
            "6.16.201.358 I slot print_timing: id  0 | task 0 | n_gen =    597, tg = 198.46 t/s, tg_3s = 198.79 t/s",
            "6.17.091.471 I slot print_timing: id  0 | task 0 | prompt eval time =     204.91 ms /  1063 tokens "
            "(    0.19 ms per token,  5187.74 tokens per second)",
            "6.17.091.478 I slot print_timing: id  0 | task 0 |        eval time =    3893.28 ms /   774 tokens "
            "(    5.04 ms per token,   198.55 tokens per second)",
        ]
    )

    summary = summarize_llama_startup_output(output)

    assert "device=Vulkan0" in summary
    assert "backend=vulkan" in summary
    assert "gpu_layer_refs=1" in summary
    assert "fa=disabled" in summary
    assert "prompt_eval_tok_s=5187.74" in summary
    assert "eval_tok_s=198.55" in summary
    assert "no allowlisted fields" not in summary


def test_current_build_cpu_only_run_is_reported_as_cpu() -> None:
    output = "0.03.437.722 W resolve_fused_ops: layer 0 is assigned to device CPU"
    assert summarize_llama_startup_output(output) == "device=CPU"


def test_current_build_summary_never_carries_line_text() -> None:
    output = "\n".join(
        [
            "0.03.437.722 W resolve_fused_ops: layer 3 is assigned to device Vulkan0 but Flash Attention "
            "over K/V rows is assigned to device CPU (usually due to missing support)",
            '0.04.000.000 I slot update: "prompt": "private test fixture content"',
            '0.04.100.000 I srv  log: model answered "private completion content"',
        ]
    )

    summary = summarize_llama_startup_output(output)

    assert "private test fixture content" not in summary
    assert "private completion content" not in summary
    assert summary.startswith("device=Vulkan0")


def test_service_logs_one_safe_startup_summary_per_runtime_start(
    monkeypatch: Any,
    tmp_path: Path,
    caplog: Any,
) -> None:
    spec = RuntimeSpec(
        name="translation",
        argv=["llama-server"],
        log_path=tmp_path / "llama-server.log",
        log_tag="TRANSLATE",
    )
    candidate = SimpleNamespace(path=Path("llama-server.exe"), variant="vulkan")
    instance = service.TranslationService.__new__(service.TranslationService)
    instance._runtime_candidates = [candidate]
    instance._gpu_requested = True
    instance._runtime = None
    instance._lock = threading.RLock()
    instance._spec = lambda: spec

    starts = 0

    def fake_start(_spec: RuntimeSpec, *, timeout_s: float) -> Any:
        nonlocal starts
        starts += 1
        _spec.log_path.write_text(
            "ggml_vulkan: Using device: NVIDIA GeForce RTX 4080\n"
            "load_tensors: offloaded 21/25 layers to GPU\n"
            "llama_print_timings: eval time = 712.42 ms (102.43 tokens per second)\n",
            encoding="utf-8",
        )
        return SimpleNamespace(spec=_spec, running=True)

    monkeypatch.setattr(service.RuntimeServer, "start", fake_start)
    caplog.set_level(logging.INFO, logger=service.log.name)

    assert instance._ensure_runtime().running
    assert instance._ensure_runtime().running

    lines = [line for line in caplog.text.splitlines() if "server startup:" in line]
    assert starts == 1
    assert len(lines) == 1
    assert "backend=vulkan" in lines[0]
    assert "offloaded=21/25" in lines[0]
    assert "eval_tok_s=102.43" in lines[0]


def test_translation_server_argv_does_not_enable_text_verbose_modes(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    config = SimpleNamespace(
        translation_model="index-translate-2b-q4-k-m",
        translation_gpu_enabled=True,
        translation_glossary="",
    )
    instance = service.TranslationService.__new__(service.TranslationService)
    instance.config = config
    instance.spec = None
    instance.runtime_path = tmp_path / "llama-server.exe"
    instance.model_path = tmp_path / "model.gguf"
    instance.gpu_enabled = True
    instance.glossary = ""
    monkeypatch.setattr(service, "work_dir", lambda: tmp_path)

    argv = instance._spec().argv

    assert "--verbose-prompt" not in argv
    assert "--log-verbose" not in argv
    assert "--verbose" not in argv
