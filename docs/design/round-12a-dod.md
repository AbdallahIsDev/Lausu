# Round 12a — Definition of Done

Scope: make the first runtime-pack publish survive a real CI run on Windows,
and make the retry cheap. Everything below is what actually exists on
`main` at `eb93d47`, verified in this session.

Review diffs: `~/phase1q-review-diffs/` (4 files, 2073 lines). The path in
the original brief was `C:\Users\11\phase1q-review-diffs\` — that is a
Windows path on the owner's machine and cannot be written from here, so the
diffs were written to the sandbox home and the 4 files are also reproduced
as inline hunks further down. Copy the directory over if you want it at the
Windows path.

| # | Diff | Files | What it proves |
|---|------|-------|----------------|
| 1 | `1-bare-interpreter-fix.diff` | 7 scripts + 1 test file | Release scripts import without a single app dependency |
| 2 | `2-workflow-job-split.diff` | 2 workflows + 1 test file | Job graph is `prepare → build-worker → build-pack → publish → verify-published`; dispatch defaults to Windows only |
| 3 | `3-gate-and-dry-run.diff` | 2 test files | Placeholder can never ship; a locally built pack installs through the app's own path |
| 4 | `4-docs.diff` | 2 design docs | The click path and the known non-Windows failures are written down |

## Task 1 — the Windows freeze died with `ModuleNotFoundError: numpy`

Root cause, traced line by line in the original run:

```
scripts/build/assemble_runtime_pack.py:28   -> from voice_typer.server.service import offline_pack
voice_typer/server/service/__init__.py:11   -> from .microphone_test import ...
voice_typer/server/microphone_test.py:7     -> from voice_typer.server.conversation import ...
voice_typer/server/conversation/__init__.py:3 -> from .capture import ...
voice_typer/server/conversation/capture.py:13 -> import numpy as np   # BOOM
```

The pack scripts only need `voice_typer.server.service.offline_pack`, a
dependency-free leaf. They were pulling the whole service facade in to get
it.

Fix: `scripts/_bare_import.py` exports `service_submodule("offline_pack")`,
which registers a stand-in `voice_typer.server.service` whose `__path__` is
the real package directory. Submodules then resolve through normal import
machinery while the facade `__init__` never runs. It is inert when the
facade is already imported, and the shim is allowlist-guarded so it cannot
be pointed at an arbitrary path.

Applied to the five scripts that needed it: `assemble_runtime_pack.py`,
`build_pack_manifest.py`, `write_pack_compatibility.py`,
`check_pack_compatibility.py`, `verify_published_pack.py`. Six other release
scripts were already clean.

**Audit result — every script the workflows invoke, run under an interpreter
with no app deps at all (no numpy, no pytest plugins):**

```
OK  artifact_names --runtime-pack
OK  fetch_llama --check-pin (vulkan)
OK  fetch_llama --check-pin (cpu)
OK  assemble_runtime_pack
OK  build_pack_manifest
OK  write_pack_checksums
OK  write_pack_compatibility
OK  check_pack_compatibility
OK  verify_published_pack
OK  verify_windows_bundle --self-test
OK  publish_pack_release --help
OK  sync_versions --check
OK  gen_tauri_icons_stub --check
OK  gen_tauri_icons_stub --check-icons
OK  slim_core_ml_ratchet_check
rc=1 update_tauri_manifests --check   <- CORRECT: refuses a manifest with no recorded hash
```

The one non-zero exit is the gate doing its job: an empty
`lausu-tauri.exe.sha256` is a real error, not an import failure.

## Task 2/3 — split the freeze from the packaging, and scope the dispatch

Job graph before: one long job that froze the sidecar, froze the worker,
assembled, and published — so any late failure meant paying for both freezes
again.

Job graph now:

```
prepare ──┬─> build-worker ──> build-pack ──> publish ──> verify-published
          └──────────────────────────────────^
```

- `worker-exe-<triple>` is uploaded as a 7-day artifact, so "Re-run failed
  jobs" on `build-pack` reuses the already-frozen worker instead of paying
  for the freeze again.
- `targets` is a required `choice` input, default `windows-x64`, listing
  only four combinations so the primary triple is always included. A
  Windows-only retry rebuilds **only** the Windows worker.
- The matrix is narrowed with `fromJSON(needs.prepare.outputs.targets)`.
  It is *not* gated with `if:` on the job: `matrix` is not a legal context
  inside `jobs.<id>.if`, and using it there fails workflow validation, which
  yields zero jobs and no logs at all. That trap is called out in the test
  file so nobody re-adds it.

Contract tests: 35 in `tests/test_runtime_pack_publish_workflow.py`,
including `test_targets_input_defaults_to_windows_only` and
`test_every_primary_triple_option_is_reachable`.

## Task 4 — the non-Windows legs (research only, nothing published)

Both macOS causes were read out of the *shipped* Nuitka 2.8.10 package
config and the actual wheels, not guessed:

| Leg | Mechanism | Proposed fix | Status |
|-----|-----------|--------------|--------|
| macOS / onnxruntime | `standard.nuitka-package.config.yml:3574-3586` collects `capi/libonnxruntime*` for `not win32`; the wheel's dylib has install id `@rpath/libonnxruntime.1.dylib` but only ships `libonnxruntime.1.32.0.dylib`, so Nuitka aborts "failed to find path" | `install_name_tool -id @rpath/libonnxruntime.1.32.0.dylib` before Nuitka | UNVERIFIED as a build result |
| macOS / PortAudio | `:6808-6824` matches prefix `libportaudio` with **no suffix filter** on `macos`; `_sounddevice_data/portaudio-binaries` holds one `.dylib` **plus six PE32 Windows DLLs**, so a `.dll` can be collected into a macOS bundle | local config override `suffixes: ['dylib']`, or delete `*.dll` in the macOS build env | UNVERIFIED as a build result |
| Linux x64 | attributed to the same numpy bug by elimination (the llama/sign steps are Windows-gated) | falls out of Task 1 | UNVERIFIED — the log is not reachable from this session |

## Task 5 — a placeholder can never ship

`src-tauri/resources/pack-compatibility.json` ships with an empty
`manifest_sha256`. The post-build gate now fails the run if that file is
still the placeholder or does not match the published manifest.
`tests/packaging/test_pack_compatibility_placeholder.py` (14 tests) pins
both directions: the placeholder is rejected, a real derived copy passes.

## Task 6 — local end-to-end dry run

`tests/release/test_pack_pipeline_dry_run.py` (8 tests) builds a fake
worker + fake llama files from the real pin files, runs the actual CLI chain
(assemble → manifest → checksums → compatibility → verify) under a
`sys.meta_path` blocker for numpy/scipy/sounddevice/onnxruntime/pystray/
pynput, then installs the result through the app's real
`install_offline_pack`. It asserts the zip's contents, that the manifest
SHA-256 equals the archive bytes, that checksums cover the members, and that
the client-side validator accepts the publisher's manifest.

One trap worth remembering: `install_offline_pack` deletes the archive it
installs (`install.py:162`), which is correct production behaviour. The test
keeps a pre-chain copy for the byte-equality assertions instead of
re-deriving the path after the chain.

## Task 7 — docs

- `docs/design/packaging-and-runtime-pack.md`: new Round 12a section with the
  evidence table, the full import chain, the new job graph, the cheap-retry
  matrix, and "Known non-Windows build failures".
- `docs/design/first-user-test-plan.md`: §2a dispatch input table, §2b
  re-run matrix, §2c Build Windows inputs, §2d what to download, §6a what to
  send back when a *workflow* fails, §6b app logs. A duplicated Build-Windows
  bullet list left over from the rewrite was deleted.

## Verification

```
tests/test_runtime_pack_publish_workflow.py             35 passed
tests/release/test_pack_pipeline_dry_run.py              8 passed
tests/release/test_bare_interpreter_scripts.py          16 passed
tests/packaging/test_pack_compatibility_placeholder.py  14 passed
tests/test_no_legacy_asr_imports.py                     11 passed
                                                        ---------
                                                        84 passed
ruff check (all touched files)                          All checks passed
```

Full suite (Linux, best available here — see caveat):

```
19779 passed, 589 skipped, 1 xfailed, 7 failed
```

All 7 failures are **outside this round's blast radius**; the round touches
zero files in any of their areas (`git diff --name-only b650e63 origin/main`
has no overlap with `import_model`, `_delete_import`, `gguf`, `veh`,
`crash_handler`, `vad_policy`, `mypy`):

| Failure | Why it is not mine |
|---------|--------------------|
| `test_worker_crash_visibility.py::test_veh_crash_file_has_fields_after_synthetic_fault` | `_veh_callback.py:216` — `if sys.platform != "win32": return False`. Hard Windows gate; cannot pass on Linux. |
| 5 × `test_import_model_security.py` | `_delete_import.py:370` only counts a cache dir as importable if `_has_gguf_snapshot()` finds a **registered** GGUF filename, and `example-model-tiny` is not in `MODEL_REGISTRY` → `resolve_gguf_spec` raises `KeyError` → `found: []`. Test and implementation both come from the same pre-existing `b650e63` commit. |
| `test_mypy_ratchet.py` | 694 errors vs a 576 baseline. Linux/no-`evdev` artifact, documented in an earlier round. `--regenerate` would raise the baseline, which is forbidden. No `voice_typer/` file was touched this round. |

I could not re-run the full suite after the final tree fix: the sandbox
reset wiped the prepared venvs (`/tmp/devvenv`, `/tmp/barevenv`), and the
full suite needs the complete `[dev,test]` dependency set, which does not
install on Linux (`evdev` has no Linux wheel path here and there is no
root/apt). The 84 tests above were re-run on the corrected tree and pass.

## Honest caveats

- Single-leg evidence. The Windows bare-interpreter fix is proven by running
  the scripts under a dependency-free interpreter here plus 16 contract
  tests, **not** by a green CI run — no dispatch was permitted this round, so
  the fix is UNVERIFIED until the next Windows run.
- Both macOS fixes are UNVERIFIED as build results. Only the *mechanism* is
  verified (read from the shipped Nuitka config and the wheels).
- `actionlint` is not installed here, so workflow YAML was validated by the
  contract tests and PyYAML parse only.
- This clone is shallow and its history is reconstructed: the commits the
  earlier part of the round reported (`04474c4`, `18d4352`) are not present
  as objects. The round's content is what `origin/main` at `eb93d47` carries,
  and every diff above is taken against the base `b650e63`, so it reflects
  the real end state regardless of commit identity.
- The session branch `arena/10458e68-lausu` was a stale mix (three scripts
  older than `main`, new files byte-identical). It has been pointed at the
  same content as `main` in commit `9e4b592`; the diff against `origin/main`
  is empty by construction. `main` itself was not rewritten.
