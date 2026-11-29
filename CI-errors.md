# CI Errors

> Generated: 2026-11-29T21:36:35Z
> Data branch commit: `e009594`

## Currently failing

### 1. Client CI — failure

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

### 2. Build Linux — failure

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

### 3. Build installer — failure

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

### 4. Build installer — failure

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

### 5. Build installer — failure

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

### 6. Build installer — failure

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

### 7. Build installer — failure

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

### 8. Build installer — failure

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

### 9. Build installer — failure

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

### 10. Build installer — failure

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

## Recent failures

### 1. CI error collector — failure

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

### 2. CI error collector — failure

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

### 3. CI error collector — failure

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

### 4. CI error collector — failure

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

### 5. CI error collector — failure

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

### 6. Client CI — failure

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

### 7. Build Linux — failure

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

### 8. CI error collector — failure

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

### 9. CI error collector — failure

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

### 10. CI error collector — failure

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

### 11. CI error collector — failure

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

### 12. CI error collector — failure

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

### 13. Client CI — failure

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

### 14. Build Linux — failure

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

### 15. CI error collector — failure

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

### 16. Client CI — failure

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

### 17. CI error collector — failure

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

### 18. Build installer — failure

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

### 19. Build installer — failure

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

### 20. Build installer — failure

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

### 21. Build installer — failure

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

### 22. Build installer — failure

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

### 23. Build installer — failure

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

### 24. Build installer — failure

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

### 25. Build installer — failure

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

### 26. Client CI — failure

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

### 27. Client CI — failure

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

### 28. CI error collector — failure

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

### 29. CI error collector — failure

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

### 30. CI error collector — failure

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

### 31. CI error collector — failure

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

### 32. Build Linux — failure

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

### 33. Client CI — failure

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

### 34. Build installer — failure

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

### 35. CI error collector — failure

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

### 36. CI error collector — failure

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

### 37. runtime-pack-publish — failure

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

### 38. CI error collector — failure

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

### 39. CI error collector — failure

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

### 40. CI error collector — failure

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

### 41. Build installer — failure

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

### 42. Client CI — failure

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

### 43. CI error collector — failure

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

### 44. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 45. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 46. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 47. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 48. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 49. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 50. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: test (ubuntu-22.04, 3.12) · Leg: ubuntu-22.04, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 51. Build installer — failure

- Run: [46277280115](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277280115) (attempt 1)
- Event: push · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 52. CI error collector — failure

- Run: [46276179399](https://github.com/AbdallahIsDev/Lausu/actions/runs/46276179399) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 53. CI error collector — failure

- Run: [46273931005](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273931005) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 54. CI error collector — failure

- Run: [46273838665](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273838665) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 55. runtime-pack-publish — failure

- Run: [46273809534](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273809534) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Resolve target scope · Leg: ubuntu-latest
- Step: Primary triple must be a selected target
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 56. CI error collector — failure

- Run: [46273005367](https://github.com/AbdallahIsDev/Lausu/actions/runs/46273005367) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 57. CI error collector — failure

- Run: [46272973823](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272973823) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 58. CI error collector — failure

- Run: [46272708703](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272708703) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 59. Client CI — failure

- Run: [46272571986](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571986) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 60. Build Linux — failure

- Run: [46272571985](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571985) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 61. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 62. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 63. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 64. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 65. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 66. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 67. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 68. Build installer — failure

- Run: [46272571948](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272571948) (attempt 1)
- Event: push · Branch: main
- Commit: `ba96efc` — docs(review): record round 12c evidence and workflow verdicts
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 69. CI error collector — failure

- Run: [46263430109](https://github.com/AbdallahIsDev/Lausu/actions/runs/46263430109) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 70. CI error collector — failure

- Run: [46262594395](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262594395) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 71. CI error collector — failure

- Run: [46262303060](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262303060) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 72. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 73. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 74. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 75. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 76. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 77. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 78. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 79. Build installer — failure

- Run: [46262190997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46262190997) (attempt 1)
- Event: push · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: test (ubuntu-22.04, 3.11) · Leg: ubuntu-22.04, 3.11
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 80. Client CI — failure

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

### 81. CI error collector — failure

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

### 82. CI error collector — failure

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

### 83. Build installer — failure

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

### 84. Client CI — failure

- Run: [46253304305](https://github.com/AbdallahIsDev/Lausu/actions/runs/46253304305) (attempt 1)
- Event: push · Branch: main
- Commit: `7be66a1` — merge: rejoin the round's history with origin/main after the workspace reset
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 85. CI error collector — failure

- Run: [46223284496](https://github.com/AbdallahIsDev/Lausu/actions/runs/46223284496) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 86. CI error collector — failure

- Run: [46223188876](https://github.com/AbdallahIsDev/Lausu/actions/runs/46223188876) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 87. CI error collector — failure

- Run: [46221958345](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221958345) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 88. CI error collector — failure

- Run: [46221384796](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221384796) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 89. CI error collector — failure

- Run: [46221149316](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221149316) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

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

### 2. CI error collector — failure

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

### 3. CI error collector — failure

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

### 4. runtime-pack-publish — failure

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

### 5. CI error collector — failure

- Run: [46263430109](https://github.com/AbdallahIsDev/Lausu/actions/runs/46263430109) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `0c55568` — fix(workflow): drop orphaned scope comments after rationale move
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46272705217](https://github.com/AbdallahIsDev/Lausu/actions/runs/46272705217) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. CI error collector — failure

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

### 7. CI error collector — failure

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

### 8. CI error collector — failure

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

### 9. CI error collector — failure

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

### 10. CodeQL — failure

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

### 11. CI error collector — failure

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

### 12. CI error collector — failure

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
