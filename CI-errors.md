# CI Errors

> Generated: 2026-11-29T18:26:32Z
> Data branch commit: `8536ef6`

## Currently failing

### 1. Build Linux — failure

- Run: [46294639799](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639799) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Client CI — failure

- Run: [46294639690](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639690) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. runtime-pack-publish — failure

- Run: [46278345033](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278345033) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Write manifest + publish release · Leg: ubuntu-latest
- Step: Publish rolling offline-pack tag (stable manifest URL)
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (ubuntu-22.04, 3.12) · Leg: ubuntu-22.04, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

## Recent failures

### 1. CI error collector — failure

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

### 2. CI error collector — failure

- Run: [46294799856](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294799856) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. Build Linux — failure

- Run: [46294639799](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639799) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo fmt --check (Tauri Rust host formatting gate)
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Client CI — failure

- Run: [46294639690](https://github.com/AbdallahIsDev/Lausu/actions/runs/46294639690) (attempt 1)
- Event: push · Branch: main
- Commit: `8536ef6` — fix(ci): mirror rolling assets and allow cheap worker reuse
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. CI error collector — failure

- Run: [46290785989](https://github.com/AbdallahIsDev/Lausu/actions/runs/46290785989) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. CI error collector — failure

- Run: [46278592081](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278592081) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. runtime-pack-publish — failure

- Run: [46278345033](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278345033) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Write manifest + publish release · Leg: ubuntu-latest
- Step: Publish rolling offline-pack tag (stable manifest URL)
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. CI error collector — failure

- Run: [46278081804](https://github.com/AbdallahIsDev/Lausu/actions/runs/46278081804) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. CI error collector — failure

- Run: [46277729848](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277729848) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. CI error collector — failure

- Run: [46277642688](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277642688) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 13. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (windows-2022, 3.12) · Leg: windows-2022, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 14. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (macos-15, 3.13) · Leg: macos-15, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 15. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 16. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 17. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: test (ubuntu-22.04, 3.12) · Leg: ubuntu-22.04, 3.12
- Step: Ruff (ratchet compare against baseline)
- Category: ruff

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 18. Build installer — failure

- Run: [46277611368](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611368) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 19. Client CI — failure

- Run: [46277611332](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611332) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 20. Client CI — failure

- Run: [46277611332](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277611332) (attempt 1)
- Event: push · Branch: main
- Commit: `66c4f60` — docs(rules): never run the full pytest suite without owner order
- Job: Security audit · Leg: n/a
- Step: (job-level failure)
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 21. CI error collector — failure

- Run: [46277412091](https://github.com/AbdallahIsDev/Lausu/actions/runs/46277412091) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `7b1a39c` — fix(ci): route output and input text through step env
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 22. Build installer — failure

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

### 23. Build installer — failure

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

### 24. Build installer — failure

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

### 25. Build installer — failure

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

### 26. Build installer — failure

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

### 27. Build installer — failure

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

### 28. Build installer — failure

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

### 29. Build installer — failure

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

### 30. CI error collector — failure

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

### 31. CI error collector — failure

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

### 32. CI error collector — failure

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

### 33. runtime-pack-publish — failure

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

### 34. CI error collector — failure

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

### 35. CI error collector — failure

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

### 36. CI error collector — failure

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

### 37. Client CI — failure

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

### 38. Build Linux — failure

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

### 39. Build installer — failure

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

### 40. Build installer — failure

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

### 41. Build installer — failure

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

### 42. Build installer — failure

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

### 43. Build installer — failure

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

### 44. Build installer — failure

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

### 45. Build installer — failure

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

### 46. Build installer — failure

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

### 47. CI error collector — failure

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

### 48. CI error collector — failure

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

### 49. CI error collector — failure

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

### 50. Build installer — failure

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

### 51. Client CI — failure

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

### 52. CI error collector — failure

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

### 53. CI error collector — failure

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

### 54. Build installer — failure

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

### 55. Client CI — failure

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

### 56. CI error collector — failure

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

### 57. CI error collector — failure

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

### 58. CI error collector — failure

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

### 59. CI error collector — failure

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

### 60. CI error collector — failure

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

### 61. CI error collector — failure

- Run: [46221049934](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221049934) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 62. Build installer — failure

- Run: [46221026265](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221026265) (attempt 1)
- Event: push · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 63. Client CI — failure

- Run: [46221026261](https://github.com/AbdallahIsDev/Lausu/actions/runs/46221026261) (attempt 1)
- Event: push · Branch: main
- Commit: `eb93d47` — docs(design): record the first publish attempt, the cheap retry path and the non-Windows failures
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 64. CI error collector — failure

- Run: [46220938910](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220938910) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `18d4352` — ci(pack): split the freeze from packing, scope dispatch to Windows by default
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 65. CI error collector — failure

- Run: [46220847015](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220847015) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `04474c4` — fix(packaging): fail closed when the dev placeholder ships as installer metadata
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 66. CI error collector — failure

- Run: [46220544212](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220544212) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `04474c4` — fix(packaging): fail closed when the dev placeholder ships as installer metadata
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 67. Build Linux — failure

- Run: [46220540068](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220540068) (attempt 1)
- Event: push · Branch: main
- Commit: `04474c4` — fix(packaging): fail closed when the dev placeholder ships as installer metadata
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 68. CI error collector — failure

- Run: [46220472766](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220472766) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2cfb7bf` — fix(release): bare-interpreter import seam for post-freeze CI scripts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 69. Build Linux — failure

- Run: [46220469152](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220469152) (attempt 1)
- Event: push · Branch: main
- Commit: `2cfb7bf` — fix(release): bare-interpreter import seam for post-freeze CI scripts
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 70. CI error collector — failure

- Run: [46219342118](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219342118) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 71. CI error collector — failure

- Run: [46219267522](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219267522) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 72. CI error collector — failure

- Run: [46218987637](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218987637) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 73. CI error collector — failure

- Run: [46218898627](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218898627) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 74. Build Linux — failure

- Run: [46218872744](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872744) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 75. Client CI — failure

- Run: [46218872654](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872654) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 76. Build installer — failure

- Run: [46218679865](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218679865) (attempt 1)
- Event: push · Branch: main
- Commit: `08fa5f4` — docs(cli): approve final CLI expansion plan and retire merged audit
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 77. CI error collector — failure

- Run: [46211490858](https://github.com/AbdallahIsDev/Lausu/actions/runs/46211490858) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 78. CI error collector — failure

- Run: [46205924185](https://github.com/AbdallahIsDev/Lausu/actions/runs/46205924185) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 79. CI error collector — failure

- Run: [46201915507](https://github.com/AbdallahIsDev/Lausu/actions/runs/46201915507) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 80. CI error collector — failure

- Run: [46201080936](https://github.com/AbdallahIsDev/Lausu/actions/runs/46201080936) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 81. Build Linux — failure

- Run: [46200502997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502997) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 82. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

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

### 2. CI error collector — failure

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

### 3. CI error collector — failure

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

### 4. CI error collector — failure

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

### 5. CI error collector — failure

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

### 6. CodeQL — failure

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

### 7. CI error collector — failure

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

### 8. CI error collector — failure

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

### 9. CI error collector — failure

- Run: [46013645462](https://github.com/AbdallahIsDev/Lausu/actions/runs/46013645462) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `d941c88` — fix(lifecycle): resolve POSIX sysconf dynamically and tidy edge-case pins
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46025889912](https://github.com/AbdallahIsDev/Lausu/actions/runs/46025889912) (success)

- Error excerpt:

```text
(no job log available)
```

### 10. CI error collector — failure

- Run: [45919343404](https://github.com/AbdallahIsDev/Lausu/actions/runs/45919343404) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ac9fd08` — docs(plugins): record live-text captures, verdicts and start-origin incident
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [46011338697](https://github.com/AbdallahIsDev/Lausu/actions/runs/46011338697) (success)

- Error excerpt:

```text
(no job log available)
```

### 11. CI error collector — failure

- Run: [45915307255](https://github.com/AbdallahIsDev/Lausu/actions/runs/45915307255) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `9c3966f` — docs(translation): record Round 4 decisions, measured CPU/GPU evidence and next gates
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45916623927](https://github.com/AbdallahIsDev/Lausu/actions/runs/45916623927) (success)

- Error excerpt:

```text
(no job log available)
```
