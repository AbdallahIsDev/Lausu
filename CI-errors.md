# CI Errors

> Generated: 2026-11-29T22:23:00Z
> Data branch commit: `42a7aaa`

## Currently failing

### 1. Build Windows — failure

- Run: [46317319141](https://github.com/AbdallahIsDev/Lausu/actions/runs/46317319141) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: build-sidecar-exe (x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json) · Leg: x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json
- Step: Build the sidecar with Nuitka (ADR-0020 §4.2)
- Category: build/freeze

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Build Windows — failure

- Run: [46317319141](https://github.com/AbdallahIsDev/Lausu/actions/runs/46317319141) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: build-worker-exe (x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json) · Leg: x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json
- Step: Build the worker binary with Nuitka (plan §4.4)
- Category: build/freeze

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. Client CI — failure

- Run: [46313105968](https://github.com/AbdallahIsDev/Lausu/actions/runs/46313105968) (attempt 1)
- Event: push · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Build Linux — failure

- Run: [46309502034](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502034) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (ubuntu-22.04, 3.11) · Leg: ubuntu-22.04, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (windows-2022, 3.13) · Leg: windows-2022, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

## Recent failures

### 1. Build Windows — failure

- Run: [46317319141](https://github.com/AbdallahIsDev/Lausu/actions/runs/46317319141) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: build-sidecar-exe (x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json) · Leg: x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json
- Step: Build the sidecar with Nuitka (ADR-0020 §4.2)
- Category: build/freeze

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Build Windows — failure

- Run: [46317319141](https://github.com/AbdallahIsDev/Lausu/actions/runs/46317319141) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: build-worker-exe (x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json) · Leg: x86_64, x86_64-pc-windows-msvc, windows-2022, tauri.windows-x86_64.conf.json
- Step: Build the worker binary with Nuitka (plan §4.4)
- Category: build/freeze

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. CI error collector — failure

- Run: [46315931206](https://github.com/AbdallahIsDev/Lausu/actions/runs/46315931206) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. CI error collector — failure

- Run: [46314260986](https://github.com/AbdallahIsDev/Lausu/actions/runs/46314260986) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. CI error collector — failure

- Run: [46313648885](https://github.com/AbdallahIsDev/Lausu/actions/runs/46313648885) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Client CI — failure

- Run: [46313105968](https://github.com/AbdallahIsDev/Lausu/actions/runs/46313105968) (attempt 1)
- Event: push · Branch: main
- Commit: `42a7aaa` — docs(review): mark RH-21 through RH-25 fixed with evidence
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. CI error collector — failure

- Run: [46310571319](https://github.com/AbdallahIsDev/Lausu/actions/runs/46310571319) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. CI error collector — failure

- Run: [46310264918](https://github.com/AbdallahIsDev/Lausu/actions/runs/46310264918) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. CI error collector — failure

- Run: [46309942732](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309942732) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. CI error collector — failure

- Run: [46309648578](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309648578) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. CI error collector — failure

- Run: [46309529105](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309529105) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. Client CI — failure

- Run: [46309502044](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502044) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 13. Build Linux — failure

- Run: [46309502034](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502034) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 14. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 15. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 16. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 17. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (ubuntu-22.04, 3.11) · Leg: ubuntu-22.04, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 18. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 19. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 20. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 21. Build installer — failure

- Run: [46309502019](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309502019) (attempt 1)
- Event: push · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: test (windows-2022, 3.13) · Leg: windows-2022, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 22. CI error collector — failure

- Run: [46309297333](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309297333) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 23. CI error collector — failure

- Run: [46309039701](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309039701) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 24. CI error collector — failure

- Run: [46308829468](https://github.com/AbdallahIsDev/Lausu/actions/runs/46308829468) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 25. CI error collector — failure

- Run: [46308628375](https://github.com/AbdallahIsDev/Lausu/actions/runs/46308628375) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 26. CI error collector — failure

- Run: [46308506054](https://github.com/AbdallahIsDev/Lausu/actions/runs/46308506054) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 27. Client CI — failure

- Run: [46308496324](https://github.com/AbdallahIsDev/Lausu/actions/runs/46308496324) (attempt 1)
- Event: push · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 28. Build Linux — failure

- Run: [46308496244](https://github.com/AbdallahIsDev/Lausu/actions/runs/46308496244) (attempt 1)
- Event: push · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 29. CI error collector — failure

- Run: [46307293688](https://github.com/AbdallahIsDev/Lausu/actions/runs/46307293688) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `04ec091` — docs(readme): stack screenshots vertically
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 30. Client CI — failure

- Run: [46306724998](https://github.com/AbdallahIsDev/Lausu/actions/runs/46306724998) (attempt 1)
- Event: push · Branch: main
- Commit: `04ec091` — docs(readme): stack screenshots vertically
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 31. CI error collector — failure

- Run: [46304951512](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304951512) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 32. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 33. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 34. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 35. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 36. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 37. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: pip-audit (fail on findings; weekly sweep handled separately)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 38. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: pip-audit (fail on findings; weekly sweep handled separately)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 39. Build installer — failure

- Run: [46304548129](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548129) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 40. Client CI — failure

- Run: [46304548075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548075) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 41. Client CI — failure

- Run: [46304548075](https://github.com/AbdallahIsDev/Lausu/actions/runs/46304548075) (attempt 1)
- Event: push · Branch: main
- Commit: `6a5babd` — docs(readme): show real Home and History screenshots at the top
- Job: Security audit · Leg: n/a
- Step: (job-level failure)
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 42. CI error collector — failure

- Run: [46300368757](https://github.com/AbdallahIsDev/Lausu/actions/runs/46300368757) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 43. CI error collector — failure

- Run: [46295933114](https://github.com/AbdallahIsDev/Lausu/actions/runs/46295933114) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 44. CI error collector — failure

- Run: [46294948027](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294948027) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 45. CI error collector — failure

- Run: [46294799856](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294799856) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 46. Build Linux — failure

- Run: [46294639799](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639799) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 47. Client CI — failure

- Run: [46294639690](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639690) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 48. Build installer — failure

- Run: [46294639681](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639681) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 49. CI error collector — failure

- Run: [46290785989](https://github.com/AbdallahIsDev/Lausu/actions/runs/46290785989) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 50. CI error collector — failure

- Run: [46278592081](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278592081) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 51. runtime-pack-publish — failure

- Run: [46278345033](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278345033) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 52. CI error collector — failure

- Run: [46278081804](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278081804) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 53. CI error collector — failure

- Run: [46277729848](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277729848) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 54. CI error collector — failure

- Run: [46277642688](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277642688) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 55. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 56. Client CI — failure

- Run: [46277611332](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611332) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 57. CI error collector — failure

- Run: [46277412091](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277412091) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 58. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 59. CI error collector — failure

- Run: [46276179399](https://github.com/AbdallahIsDev/Lausu/actions/runs/46276179399) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 60. CI error collector — failure

- Run: [46273931005](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273931005) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 61. CI error collector — failure

- Run: [46273838665](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273838665) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 62. runtime-pack-publish — failure

- Run: [46273809534](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273809534) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 63. CI error collector — failure

- Run: [46273005367](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273005367) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 64. CI error collector — failure

- Run: [46272973823](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272973823) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 65. CI error collector — failure

- Run: [46272708703](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272708703) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 66. Client CI — failure

- Run: [46272571986](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571986) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 67. Build Linux — failure

- Run: [46272571985](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571985) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 68. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 69. CI error collector — failure

- Run: [46263430109](https://github.com/AbdallahIsDev/Lausu/actions/runs/46263430109) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 70. CI error collector — failure

- Run: [46262594395](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262594395) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 71. CI error collector — failure

- Run: [46262303060](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262303060) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 72. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 73. Client CI — failure

- Run: [46262190969](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190969) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 74. CI error collector — failure

- Run: [46253682700](https://github.com/AbdallahIsDev/Lausu/actions/runs/46253682700) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `7be66a1` — merge: rejoin the round's history with origin/main after the workspace reset
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 75. CI error collector — failure

- Run: [46253407749](https://github.com/AbdallahIsDev/Lausu/actions/runs/46253407749) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `7be66a1` — merge: rejoin the round's history with origin/main after the workspace reset
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 76. Build installer — failure

- Run: [46253304316](https://github.com/AbdallahIsDev/Lausu/actions/runs/46253304316) (attempt 1)
- Event: push · Branch: main
- Commit: `7be66a1` — merge: rejoin the round's history with origin/main after the workspace reset
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

- Run: [46310571319](https://github.com/AbdallahIsDev/Lausu/actions/runs/46310571319) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46313093438](https://github.com/AbdallahIsDev/Lausu/actions/runs/46313093438) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

- Run: [46309648578](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309648578) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `e862ec3` — fix(models): keep Plugins tab while the plugin gate probe resolves
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46309812684](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309812684) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. CI error collector — failure

- Run: [46309297333](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309297333) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2c50a8e` — fix(models): restore the last viewed tab on every visit
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46309508673](https://github.com/AbdallahIsDev/Lausu/actions/runs/46309508673) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. CI error collector — failure

- Run: [46294948027](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294948027) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46295236805](https://github.com/AbdallahIsDev/Lausu/actions/runs/46295236805) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. runtime-pack-publish — failure

- Run: [46278345033](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278345033) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46294848989](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294848989) (success)

- Error excerpt:

```text
(no job log available)
```

### 6. CI error collector — failure

- Run: [46263430109](https://github.com/AbdallahIsDev/Lausu/actions/runs/46263430109) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46272705217](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272705217) (success)

- Error excerpt:

```text
(no job log available)
```

### 7. CI error collector — failure

- Run: [46220938910](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220938910) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `18d4352` — ci(pack): split the freeze from packing, scope dispatch to Windows by default
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46220959709](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220959709) (success)

- Error excerpt:

```text
(no job log available)
```

### 8. CI error collector — failure

- Run: [46220544212](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220544212) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `04474c4` — fix(packaging): fail closed when the dev placeholder ships as installer metadata
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46220571786](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220571786) (success)

- Error excerpt:

```text
(no job log available)
```

### 9. CI error collector — failure

- Run: [46219342118](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219342118) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46219776078](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219776078) (success)

- Error excerpt:

```text
(no job log available)
```

### 10. CI error collector — failure

- Run: [46196509688](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196509688) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46200866667](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200866667) (success)

- Error excerpt:

```text
(no job log available)
```

### 11. CodeQL — failure

- Run: [46196063007](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196063007) (attempt 1)
- Event: push · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46200502993](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502993) (success)

- Error excerpt:

```text
(no job log available)
```

### 12. CI error collector — failure

- Run: [46083334627](https://github.com/AbdallahIsDev/Lausu/actions/runs/46083334627) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8279d3f` — docs(audit): inventory the existing CLI and map the agent-CLI gap
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46084053764](https://github.com/AbdallahIsDev/Lausu/actions/runs/46084053764) (success)

- Error excerpt:

```text
(no job log available)
```

### 13. CI error collector — failure

- Run: [46060018252](https://github.com/AbdallahIsDev/Lausu/actions/runs/46060018252) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46076358252](https://github.com/AbdallahIsDev/Lausu/actions/runs/46076358252) (success)

- Error excerpt:

```text
(no job log available)
```
