# CI Errors

> Generated: 2026-12-04T00:17:28Z
> Data branch commit: `2384cf5`

## Currently failing

### 1. Client CI — failure

- Run: [47232426717](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232426717) (attempt 1)
- Event: push · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: npm audit (high+ only)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Build Linux — failure

- Run: [47232375637](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375637) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: Pre-commit hygiene · Leg: ubuntu-22.04
- Step: Run pre-commit hygiene hooks
- Category: pre-commit hygiene

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (windows-2022, 3.13) · Leg: windows-2022, 3.13
- Step: mypy (ratchet compare against baseline)
- Category: mypy ratchet

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: mypy (ratchet compare against baseline)
- Category: mypy ratchet

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build Windows — failure

- Run: [46741378506](https://github.com/AbdallahIsDev/Lausu/actions/runs/46741378506) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Recent failures

### 1. CI error collector — failure

- Run: [47234591196](https://github.com/AbdallahIsDev/Lausu/actions/runs/47234591196) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

- Run: [47233342792](https://github.com/AbdallahIsDev/Lausu/actions/runs/47233342792) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. CI error collector — failure

- Run: [47232703367](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232703367) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. CI error collector — failure

- Run: [47232558631](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232558631) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. CI error collector — failure

- Run: [47232483474](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232483474) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. CI error collector — failure

- Run: [47232452609](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232452609) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Client CI — failure

- Run: [47232426717](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232426717) (attempt 1)
- Event: push · Branch: main
- Commit: `2384cf5` — fix(translation): annotate the engine handle for mypy
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: npm audit (high+ only)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build Linux — failure

- Run: [47232375637](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375637) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: Pre-commit hygiene · Leg: ubuntu-22.04
- Step: Run pre-commit hygiene hooks
- Category: pre-commit hygiene

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (windows-2022, 3.13) · Leg: windows-2022, 3.13
- Step: mypy (ratchet compare against baseline)
- Category: mypy ratchet

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 13. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: mypy (ratchet compare against baseline)
- Category: mypy ratchet

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 14. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 15. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 16. Build installer — failure

- Run: [47232375617](https://github.com/AbdallahIsDev/Lausu/actions/runs/47232375617) (attempt 1)
- Event: push · Branch: main
- Commit: `4745e59` — docs: incremental translation approved as opt-in, plus gate timeout
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 17. CI error collector — failure

- Run: [47217070006](https://github.com/AbdallahIsDev/Lausu/actions/runs/47217070006) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 18. CI error collector — failure

- Run: [47216787071](https://github.com/AbdallahIsDev/Lausu/actions/runs/47216787071) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 19. CI error collector — failure

- Run: [47214466018](https://github.com/AbdallahIsDev/Lausu/actions/runs/47214466018) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 20. Build installer — failure

- Run: [47214196516](https://github.com/AbdallahIsDev/Lausu/actions/runs/47214196516) (attempt 1)
- Event: push · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 21. Build Linux — failure

- Run: [47214196135](https://github.com/AbdallahIsDev/Lausu/actions/runs/47214196135) (attempt 1)
- Event: push · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 22. Client CI — failure

- Run: [47214196090](https://github.com/AbdallahIsDev/Lausu/actions/runs/47214196090) (attempt 1)
- Event: push · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 23. CI error collector — failure

- Run: [47167010141](https://github.com/AbdallahIsDev/Lausu/actions/runs/47167010141) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 24. CI error collector — failure

- Run: [47157292987](https://github.com/AbdallahIsDev/Lausu/actions/runs/47157292987) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 25. CI error collector — failure

- Run: [47156255495](https://github.com/AbdallahIsDev/Lausu/actions/runs/47156255495) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 26. CI error collector — failure

- Run: [47155546952](https://github.com/AbdallahIsDev/Lausu/actions/runs/47155546952) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 27. CI error collector — failure

- Run: [47155371388](https://github.com/AbdallahIsDev/Lausu/actions/runs/47155371388) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 28. Build Linux — failure

- Run: [47155226934](https://github.com/AbdallahIsDev/Lausu/actions/runs/47155226934) (attempt 1)
- Event: push · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 29. Client CI — failure

- Run: [47155226680](https://github.com/AbdallahIsDev/Lausu/actions/runs/47155226680) (attempt 1)
- Event: push · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 30. Build installer — failure

- Run: [47155226628](https://github.com/AbdallahIsDev/Lausu/actions/runs/47155226628) (attempt 1)
- Event: push · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 31. CI error collector — failure

- Run: [47047806619](https://github.com/AbdallahIsDev/Lausu/actions/runs/47047806619) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 32. CI error collector — failure

- Run: [47027844582](https://github.com/AbdallahIsDev/Lausu/actions/runs/47027844582) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 33. CI error collector — failure

- Run: [47021726459](https://github.com/AbdallahIsDev/Lausu/actions/runs/47021726459) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 34. CI error collector — failure

- Run: [47020356413](https://github.com/AbdallahIsDev/Lausu/actions/runs/47020356413) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 35. CI error collector — failure

- Run: [47020019806](https://github.com/AbdallahIsDev/Lausu/actions/runs/47020019806) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 36. CI error collector — failure

- Run: [47019883294](https://github.com/AbdallahIsDev/Lausu/actions/runs/47019883294) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 37. Client CI — failure

- Run: [47019817067](https://github.com/AbdallahIsDev/Lausu/actions/runs/47019817067) (attempt 1)
- Event: push · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 38. Build installer — failure

- Run: [47019816966](https://github.com/AbdallahIsDev/Lausu/actions/runs/47019816966) (attempt 1)
- Event: push · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 39. Build Linux — failure

- Run: [47019816919](https://github.com/AbdallahIsDev/Lausu/actions/runs/47019816919) (attempt 1)
- Event: push · Branch: main
- Commit: `e56961c` — fix: harden worker and crash diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 40. CI error collector — failure

- Run: [46995865023](https://github.com/AbdallahIsDev/Lausu/actions/runs/46995865023) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 41. CI error collector — failure

- Run: [46994313928](https://github.com/AbdallahIsDev/Lausu/actions/runs/46994313928) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 42. CI error collector — failure

- Run: [46993959689](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993959689) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 43. CI error collector — failure

- Run: [46993851226](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993851226) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 44. Client CI — failure

- Run: [46993725427](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725427) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 45. Build Linux — failure

- Run: [46993725362](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725362) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 46. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 47. CI error collector — failure

- Run: [46794135274](https://github.com/AbdallahIsDev/Lausu/actions/runs/46794135274) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 48. CI error collector — failure

- Run: [46783583075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46783583075) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 49. CI error collector — failure

- Run: [46781205860](https://github.com/AbdallahIsDev/Lausu/actions/runs/46781205860) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 50. CI error collector — failure

- Run: [46780213470](https://github.com/AbdallahIsDev/Lausu/actions/runs/46780213470) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 51. CI error collector — failure

- Run: [46780061988](https://github.com/AbdallahIsDev/Lausu/actions/runs/46780061988) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 52. Build installer — failure

- Run: [46779972897](https://github.com/AbdallahIsDev/Lausu/actions/runs/46779972897) (attempt 1)
- Event: push · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 53. Client CI — failure

- Run: [46779972870](https://github.com/AbdallahIsDev/Lausu/actions/runs/46779972870) (attempt 1)
- Event: push · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 54. CI error collector — failure

- Run: [46779308835](https://github.com/AbdallahIsDev/Lausu/actions/runs/46779308835) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `1294c71` — docs(plugin): explain discarded tabs and the Chrome keep-active setting
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 55. CI error collector — failure

- Run: [46777721162](https://github.com/AbdallahIsDev/Lausu/actions/runs/46777721162) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `1294c71` — docs(plugin): explain discarded tabs and the Chrome keep-active setting
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 56. Build installer — failure

- Run: [46777638829](https://github.com/AbdallahIsDev/Lausu/actions/runs/46777638829) (attempt 1)
- Event: push · Branch: main
- Commit: `1294c71` — docs(plugin): explain discarded tabs and the Chrome keep-active setting
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 57. Client CI — failure

- Run: [46777638725](https://github.com/AbdallahIsDev/Lausu/actions/runs/46777638725) (attempt 1)
- Event: push · Branch: main
- Commit: `1294c71` — docs(plugin): explain discarded tabs and the Chrome keep-active setting
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 58. CI error collector — failure

- Run: [46765236665](https://github.com/AbdallahIsDev/Lausu/actions/runs/46765236665) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 59. CI error collector — failure

- Run: [46757623071](https://github.com/AbdallahIsDev/Lausu/actions/runs/46757623071) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 60. CI error collector — failure

- Run: [46755250927](https://github.com/AbdallahIsDev/Lausu/actions/runs/46755250927) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 61. CI error collector — failure

- Run: [46754739910](https://github.com/AbdallahIsDev/Lausu/actions/runs/46754739910) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 62. Build Linux — failure

- Run: [46754637402](https://github.com/AbdallahIsDev/Lausu/actions/runs/46754637402) (attempt 1)
- Event: push · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 63. Client CI — failure

- Run: [46754637187](https://github.com/AbdallahIsDev/Lausu/actions/runs/46754637187) (attempt 1)
- Event: push · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 64. Build installer — failure

- Run: [46754637014](https://github.com/AbdallahIsDev/Lausu/actions/runs/46754637014) (attempt 1)
- Event: push · Branch: main
- Commit: `446702f` — ci: drop the remaining interpolated jq uses and fail the size gates closed
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 65. CI error collector — failure

- Run: [46754207251](https://github.com/AbdallahIsDev/Lausu/actions/runs/46754207251) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 66. CI error collector — failure

- Run: [46749470669](https://github.com/AbdallahIsDev/Lausu/actions/runs/46749470669) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 67. CI error collector — failure

- Run: [46743031219](https://github.com/AbdallahIsDev/Lausu/actions/runs/46743031219) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

- Run: [47217070006](https://github.com/AbdallahIsDev/Lausu/actions/runs/47217070006) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a09c025` — fix(worker): clear a needless bool, and pin the env allowlist
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [47224602968](https://github.com/AbdallahIsDev/Lausu/actions/runs/47224602968) (success)

- Error excerpt:

```text
(no job log available)
```

### 2. CI error collector — failure

- Run: [47167010141](https://github.com/AbdallahIsDev/Lausu/actions/runs/47167010141) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a47462f` — docs(history): document safe manual backup restore
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [47214291630](https://github.com/AbdallahIsDev/Lausu/actions/runs/47214291630) (success)

- Error excerpt:

```text
(no job log available)
```

### 3. CI error collector — failure

- Run: [46995865023](https://github.com/AbdallahIsDev/Lausu/actions/runs/46995865023) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [47002573548](https://github.com/AbdallahIsDev/Lausu/actions/runs/47002573548) (success)

- Error excerpt:

```text
(no job log available)
```

### 4. CI error collector — failure

- Run: [46783583075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46783583075) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46786191083](https://github.com/AbdallahIsDev/Lausu/actions/runs/46786191083) (success)

- Error excerpt:

```text
(no job log available)
```

### 5. CI error collector — failure

- Run: [46738662718](https://github.com/AbdallahIsDev/Lausu/actions/runs/46738662718) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46740383900](https://github.com/AbdallahIsDev/Lausu/actions/runs/46740383900) (success)

- Error excerpt:

```text
(no job log available)
```

### 6. CI error collector — failure

- Run: [46737673707](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737673707) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46737872508](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737872508) (success)

- Error excerpt:

```text
(no job log available)
```

### 7. CI error collector — failure

- Run: [46689966933](https://github.com/AbdallahIsDev/Lausu/actions/runs/46689966933) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46700256897](https://github.com/AbdallahIsDev/Lausu/actions/runs/46700256897) (success)

- Error excerpt:

```text
(no job log available)
```

### 8. Build Windows — failure

- Run: [46689864751](https://github.com/AbdallahIsDev/Lausu/actions/runs/46689864751) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46690251808](https://github.com/AbdallahIsDev/Lausu/actions/runs/46690251808) (success)

- Error excerpt:

```text
(no job log available)
```

### 9. Build installer — failure

- Run: [46467269351](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467269351) (attempt 1)
- Event: push · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46523818830](https://github.com/AbdallahIsDev/Lausu/actions/runs/46523818830) (success)

- Error excerpt:

```text
(no job log available)
```

### 10. CI error collector — failure

- Run: [46467546311](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467546311) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46468118787](https://github.com/AbdallahIsDev/Lausu/actions/runs/46468118787) (success)

- Error excerpt:

```text
(no job log available)
```

### 11. CI error collector — failure

- Run: [46457642102](https://github.com/AbdallahIsDev/Lausu/actions/runs/46457642102) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46457728037](https://github.com/AbdallahIsDev/Lausu/actions/runs/46457728037) (success)

- Error excerpt:

```text
(no job log available)
```

### 12. CI error collector — failure

- Run: [46434326882](https://github.com/AbdallahIsDev/Lausu/actions/runs/46434326882) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46442756970](https://github.com/AbdallahIsDev/Lausu/actions/runs/46442756970) (success)

- Error excerpt:

```text
(no job log available)
```

### 13. CI error collector — failure

- Run: [46395382833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46395382833) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `544b662` — docs(translation): record long-dictation truncation investigation and decision
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46396503602](https://github.com/AbdallahIsDev/Lausu/actions/runs/46396503602) (success)

- Error excerpt:

```text
(no job log available)
```

### 14. CI error collector — failure

- Run: [46328019926](https://github.com/AbdallahIsDev/Lausu/actions/runs/46328019926) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `bc1f468` — fix(manifest): validate every binary for the scoped triple
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46332886589](https://github.com/AbdallahIsDev/Lausu/actions/runs/46332886589) (success)

- Error excerpt:

```text
(no job log available)
```
