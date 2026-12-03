# CI Errors

> Generated: 2026-12-03T00:21:22Z
> Data branch commit: `a30b1c4`

## Currently failing

### 1. Client CI — failure

- Run: [46993725427](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725427) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: npm audit (high+ only)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Build Linux — failure

- Run: [46993725362](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725362) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: (job-level failure)
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Pre-commit hygiene · Leg: ubuntu-22.04
- Step: Run pre-commit hygiene hooks
- Category: pre-commit hygiene

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Run tests with coverage
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (ubuntu-22.04, 3.11) · Leg: ubuntu-22.04, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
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

- Run: [46995865023](https://github.com/AbdallahIsDev/Lausu/actions/runs/46995865023) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

- Run: [46994313928](https://github.com/AbdallahIsDev/Lausu/actions/runs/46994313928) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. CI error collector — failure

- Run: [46993959689](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993959689) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. CI error collector — failure

- Run: [46993851226](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993851226) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Client CI — failure

- Run: [46993725427](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725427) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: npm audit (high+ only)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build Linux — failure

- Run: [46993725362](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725362) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: (job-level failure)
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Pre-commit hygiene · Leg: ubuntu-22.04
- Step: Run pre-commit hygiene hooks
- Category: pre-commit hygiene

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Run tests with coverage
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 13. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (ubuntu-22.04, 3.11) · Leg: ubuntu-22.04, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 14. Build installer — failure

- Run: [46993725210](https://github.com/AbdallahIsDev/Lausu/actions/runs/46993725210) (attempt 1)
- Event: push · Branch: main
- Commit: `a30b1c4` — fix(history): secure verified backup temp snapshots
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 15. CI error collector — failure

- Run: [46794135274](https://github.com/AbdallahIsDev/Lausu/actions/runs/46794135274) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 16. CI error collector — failure

- Run: [46783583075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46783583075) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 17. CI error collector — failure

- Run: [46781205860](https://github.com/AbdallahIsDev/Lausu/actions/runs/46781205860) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 18. CI error collector — failure

- Run: [46780213470](https://github.com/AbdallahIsDev/Lausu/actions/runs/46780213470) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 19. CI error collector — failure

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

### 20. Build installer — failure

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

### 21. Client CI — failure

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

### 22. CI error collector — failure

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

### 23. CI error collector — failure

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

### 24. Build installer — failure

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

### 25. Client CI — failure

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

### 26. CI error collector — failure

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

### 27. CI error collector — failure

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

### 28. CI error collector — failure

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

### 29. CI error collector — failure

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

### 30. Build Linux — failure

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

### 31. Client CI — failure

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

### 32. Build installer — failure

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

### 33. CI error collector — failure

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

### 34. CI error collector — failure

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

### 35. CI error collector — failure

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

### 36. Build Windows — failure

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

### 37. CI error collector — failure

- Run: [46738662718](https://github.com/AbdallahIsDev/Lausu/actions/runs/46738662718) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 38. CI error collector — failure

- Run: [46737673707](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737673707) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 39. Build installer — failure

- Run: [46737578109](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737578109) (attempt 1)
- Event: push · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 40. Client CI — failure

- Run: [46737578054](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737578054) (attempt 1)
- Event: push · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 41. Build Linux — failure

- Run: [46737577238](https://github.com/AbdallahIsDev/Lausu/actions/runs/46737577238) (attempt 1)
- Event: push · Branch: main
- Commit: `8364a09` — docs: second-user checklist matches the fixed pack path
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 42. Client CI — failure

- Run: [46731591503](https://github.com/AbdallahIsDev/Lausu/actions/runs/46731591503) (attempt 1)
- Event: push · Branch: main
- Commit: `7c2da05` — docs: second-user test checklist with verified pack/model/log facts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 43. Build installer — failure

- Run: [46731591260](https://github.com/AbdallahIsDev/Lausu/actions/runs/46731591260) (attempt 1)
- Event: push · Branch: main
- Commit: `7c2da05` — docs: second-user test checklist with verified pack/model/log facts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 44. CI error collector — failure

- Run: [46689966933](https://github.com/AbdallahIsDev/Lausu/actions/runs/46689966933) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 45. Build Windows — failure

- Run: [46689864751](https://github.com/AbdallahIsDev/Lausu/actions/runs/46689864751) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 46. CI error collector — failure

- Run: [46523977342](https://github.com/AbdallahIsDev/Lausu/actions/runs/46523977342) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 47. CI error collector — failure

- Run: [46480651640](https://github.com/AbdallahIsDev/Lausu/actions/runs/46480651640) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 48. CI error collector — failure

- Run: [46479787273](https://github.com/AbdallahIsDev/Lausu/actions/runs/46479787273) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 49. CI error collector — failure

- Run: [46470159789](https://github.com/AbdallahIsDev/Lausu/actions/runs/46470159789) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 50. CI error collector — failure

- Run: [46469432792](https://github.com/AbdallahIsDev/Lausu/actions/runs/46469432792) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 51. CI error collector — failure

- Run: [46467546311](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467546311) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 52. CI error collector — failure

- Run: [46467329702](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467329702) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 53. Build installer — failure

- Run: [46467269351](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467269351) (attempt 1)
- Event: push · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 54. Client CI — failure

- Run: [46467269328](https://github.com/AbdallahIsDev/Lausu/actions/runs/46467269328) (attempt 1)
- Event: push · Branch: main
- Commit: `2841ea6` — typing: fix mypy ratchet regressions on current main
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 55. Build installer — failure

- Run: [46465376182](https://github.com/AbdallahIsDev/Lausu/actions/runs/46465376182) (attempt 1)
- Event: push · Branch: main
- Commit: `3120216` — Merge pull request #163 from AbdallahIsDev/arena/700d2a8c-lausu
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 56. Client CI — failure

- Run: [46465376176](https://github.com/AbdallahIsDev/Lausu/actions/runs/46465376176) (attempt 1)
- Event: push · Branch: main
- Commit: `3120216` — Merge pull request #163 from AbdallahIsDev/arena/700d2a8c-lausu
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 57. CI error collector — failure

- Run: [46457642102](https://github.com/AbdallahIsDev/Lausu/actions/runs/46457642102) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 58. CI error collector — failure

- Run: [46455320438](https://github.com/AbdallahIsDev/Lausu/actions/runs/46455320438) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 59. CI error collector — failure

- Run: [46455007984](https://github.com/AbdallahIsDev/Lausu/actions/runs/46455007984) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 60. CI error collector — failure

- Run: [46434326882](https://github.com/AbdallahIsDev/Lausu/actions/runs/46434326882) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 61. CI error collector — failure

- Run: [46432396490](https://github.com/AbdallahIsDev/Lausu/actions/runs/46432396490) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 62. CI error collector — failure

- Run: [46432380251](https://github.com/AbdallahIsDev/Lausu/actions/runs/46432380251) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 63. Build installer — failure

- Run: [46431751620](https://github.com/AbdallahIsDev/Lausu/actions/runs/46431751620) (attempt 1)
- Event: push · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 64. Client CI — failure

- Run: [46431751613](https://github.com/AbdallahIsDev/Lausu/actions/runs/46431751613) (attempt 1)
- Event: push · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 65. Build Linux — failure

- Run: [46431751609](https://github.com/AbdallahIsDev/Lausu/actions/runs/46431751609) (attempt 1)
- Event: push · Branch: main
- Commit: `e50ba18` — fix(ci): harden standalone path, MSI output and freeze evidence names
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 66. CI error collector — failure

- Run: [46405241454](https://github.com/AbdallahIsDev/Lausu/actions/runs/46405241454) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `544b662` — docs(translation): record long-dictation truncation investigation and decision
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 67. CI error collector — failure

- Run: [46404288349](https://github.com/AbdallahIsDev/Lausu/actions/runs/46404288349) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `544b662` — docs(translation): record long-dictation truncation investigation and decision
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

- Run: [46783583075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46783583075) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `456b2a9` — feat(plugin): log a full hotkey-start timeline at INFO
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46786191083](https://github.com/AbdallahIsDev/Lausu/actions/runs/46786191083) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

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

### 3. CI error collector — failure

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

### 4. CI error collector — failure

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

### 5. Build Windows — failure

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

### 6. Build installer — failure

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

### 7. CI error collector — failure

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

### 8. CI error collector — failure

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

### 9. CI error collector — failure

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

### 10. CI error collector — failure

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

### 11. CI error collector — failure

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

### 12. CI error collector — failure

- Run: [46319881268](https://github.com/AbdallahIsDev/Lausu/actions/runs/46319881268) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `33cb4c0` — docs(review): record reviewer follow-up fixes for RH-21 to RH-23
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46320207993](https://github.com/AbdallahIsDev/Lausu/actions/runs/46320207993) (success)

- Error excerpt:

```text
(no job log available)
```

### 13. CI error collector — failure

- Run: [46315931206](https://github.com/AbdallahIsDev/Lausu/actions/runs/46315931206) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46317469805](https://github.com/AbdallahIsDev/Lausu/actions/runs/46317469805) (success)

- Error excerpt:

```text
(no job log available)
```

### 14. CI error collector — failure

- Run: [46310571319](https://github.com/AbdallahIsDev/Lausu/actions/runs/46310571319) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46313093438](https://github.com/AbdallahIsDev/Lausu/actions/runs/46313093438) (success)

- Error excerpt:

```text
(no job log available)
```

### 15. CI error collector — failure

- Run: [46309648578](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309648578) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46309812684](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309812684) (success)

- Error excerpt:

```text
(no job log available)
```

### 16. CI error collector — failure

- Run: [46309297333](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309297333) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46309508673](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309508673) (success)

- Error excerpt:

```text
(no job log available)
```
