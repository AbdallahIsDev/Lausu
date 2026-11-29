# CI Errors

> Generated: 2026-11-29T03:29:38Z
> Data branch commit: `04474c4`

## Currently failing

### 1. Build Linux — failure

- Run: [46218872744](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872744) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. Client CI — failure

- Run: [46218872654](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872654) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Run tests with coverage
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (ubuntu-22.04, 3.12) · Leg: ubuntu-22.04, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. runtime-pack-publish — failure

- Run: [46198730552](https://github.com/AbdallahIsDev/Lausu/actions/runs/46198730552) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Recent failures

### 1. CI error collector — failure

- Run: [46220544212](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220544212) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `04474c4` — fix(packaging): fail closed when the dev placeholder ships as installer metadata
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

- Run: [46220472766](https://github.com/AbdallahIsDev/Lausu/actions/runs/46220472766) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2cfb7bf` — fix(release): bare-interpreter import seam for post-freeze CI scripts
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 3. CI error collector — failure

- Run: [46219342118](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219342118) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 4. CI error collector — failure

- Run: [46219267522](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219267522) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 5. CI error collector — failure

- Run: [46218987637](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218987637) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 6. CI error collector — failure

- Run: [46218898627](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218898627) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 7. Build Linux — failure

- Run: [46218872744](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872744) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 8. Client CI — failure

- Run: [46218872654](https://github.com/AbdallahIsDev/Lausu/actions/runs/46218872654) (attempt 1)
- Event: push · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Typecheck + Lint + Test · Leg: ubuntu-22.04
- Step: Test (Vitest + coverage)
- Category: eslint/vitest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 9. CI error collector — failure

- Run: [46211490858](https://github.com/AbdallahIsDev/Lausu/actions/runs/46211490858) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 10. CI error collector — failure

- Run: [46205924185](https://github.com/AbdallahIsDev/Lausu/actions/runs/46205924185) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 11. CI error collector — failure

- Run: [46201915507](https://github.com/AbdallahIsDev/Lausu/actions/runs/46201915507) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 12. CI error collector — failure

- Run: [46201080936](https://github.com/AbdallahIsDev/Lausu/actions/runs/46201080936) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 13. Build Linux — failure

- Run: [46200502997](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502997) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: smoke-cargo-check · Leg: ubuntu-22.04
- Step: cargo test (Tauri Rust host unit tests)
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 14. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Product namespaces use com.Lausu.* · Leg: ubuntu-22.04
- Step: Run product-namespace drift guard
- Category: gate

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 15. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: Rust clippy + cargo audit · Leg: ubuntu-22.04
- Step: Run rustsec/audit-check@v2
- Category: cargo test/clippy/audit

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 16. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (macos-15, 3.11) · Leg: macos-15, 3.11
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 17. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (windows-2022, 3.11) · Leg: windows-2022, 3.11
- Step: Run tests with coverage
- Category: infrastructure/cancelled/timeout

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 18. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (ubuntu-22.04, 3.12) · Leg: ubuntu-22.04, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 19. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (macos-15, 3.12) · Leg: macos-15, 3.12
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 20. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: test (ubuntu-22.04, 3.13) · Leg: ubuntu-22.04, 3.13
- Step: Run tests with coverage
- Category: pytest

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 21. Build installer — failure

- Run: [46200502833](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502833) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: slow-tests · Leg: ubuntu-22.04
- Step: Run slow manual-script wrappers
- Category: other

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 22. Client CI — failure

- Run: [46200502829](https://github.com/AbdallahIsDev/Lausu/actions/runs/46200502829) (attempt 1)
- Event: push · Branch: main
- Commit: `4533f2b` — fix(dev): commit dev placeholder for pack compatibility resource
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 23. runtime-pack-publish — failure

- Run: [46198730552](https://github.com/AbdallahIsDev/Lausu/actions/runs/46198730552) (attempt 1)
- Event: workflow_dispatch · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 24. CI error collector — failure

- Run: [46196509688](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196509688) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 25. CI error collector — failure

- Run: [46196459807](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196459807) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 26. CI error collector — failure

- Run: [46196315863](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196315863) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 27. CI error collector — failure

- Run: [46196198154](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196198154) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 28. Build installer — failure

- Run: [46196063128](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196063128) (attempt 1)
- Event: push · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 29. Client CI — failure

- Run: [46196063084](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196063084) (attempt 1)
- Event: push · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 30. Build Linux — failure

- Run: [46196063066](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196063066) (attempt 1)
- Event: push · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 31. CodeQL — failure

- Run: [46196063007](https://github.com/AbdallahIsDev/Lausu/actions/runs/46196063007) (attempt 1)
- Event: push · Branch: main
- Commit: `6445e96` — fix(tests): isolate resolver-ordering test from the global runtime seam
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 32. CI error collector — failure

- Run: [46166019391](https://github.com/AbdallahIsDev/Lausu/actions/runs/46166019391) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 33. CI error collector — failure

- Run: [46165797346](https://github.com/AbdallahIsDev/Lausu/actions/runs/46165797346) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 34. CI error collector — failure

- Run: [46165379888](https://github.com/AbdallahIsDev/Lausu/actions/runs/46165379888) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 35. CI error collector — failure

- Run: [46165191550](https://github.com/AbdallahIsDev/Lausu/actions/runs/46165191550) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 36. CI error collector — failure

- Run: [46165025599](https://github.com/AbdallahIsDev/Lausu/actions/runs/46165025599) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 37. Build Linux — failure

- Run: [46164888431](https://github.com/AbdallahIsDev/Lausu/actions/runs/46164888431) (attempt 1)
- Event: push · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 38. Client CI — failure

- Run: [46164888397](https://github.com/AbdallahIsDev/Lausu/actions/runs/46164888397) (attempt 1)
- Event: push · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 39. Build installer — failure

- Run: [46164888391](https://github.com/AbdallahIsDev/Lausu/actions/runs/46164888391) (attempt 1)
- Event: push · Branch: main
- Commit: `dadcaac` — fix(types): type ctores function pointers dynamically in VEH diagnostics
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 40. CI error collector — failure

- Run: [46157409026](https://github.com/AbdallahIsDev/Lausu/actions/runs/46157409026) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 41. CI error collector — failure

- Run: [46154645569](https://github.com/AbdallahIsDev/Lausu/actions/runs/46154645569) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 42. CI error collector — failure

- Run: [46154487087](https://github.com/AbdallahIsDev/Lausu/actions/runs/46154487087) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 43. CI error collector — failure

- Run: [46153870601](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153870601) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 44. CI error collector — failure

- Run: [46153853908](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153853908) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 45. CI error collector — failure

- Run: [46153680805](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153680805) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 46. Client CI — failure

- Run: [46153552447](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153552447) (attempt 1)
- Event: push · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 47. Build installer — failure

- Run: [46153552438](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153552438) (attempt 1)
- Event: push · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 48. Build Linux — failure

- Run: [46153552395](https://github.com/AbdallahIsDev/Lausu/actions/runs/46153552395) (attempt 1)
- Event: push · Branch: main
- Commit: `2efdf2e` — fix(types): widen load-refusal dedup key annotation
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 49. CI error collector — failure

- Run: [46087620608](https://github.com/AbdallahIsDev/Lausu/actions/runs/46087620608) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `69dd78c` — docs(audit): addendum on bare lausu launch bug and entry-point grammar
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 50. CI error collector — failure

- Run: [46086906482](https://github.com/AbdallahIsDev/Lausu/actions/runs/46086906482) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `69dd78c` — docs(audit): addendum on bare lausu launch bug and entry-point grammar
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 51. Client CI — failure

- Run: [46086613701](https://github.com/AbdallahIsDev/Lausu/actions/runs/46086613701) (attempt 1)
- Event: push · Branch: main
- Commit: `69dd78c` — docs(audit): addendum on bare lausu launch bug and entry-point grammar
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 52. Build installer — failure

- Run: [46086613691](https://github.com/AbdallahIsDev/Lausu/actions/runs/46086613691) (attempt 1)
- Event: push · Branch: main
- Commit: `69dd78c` — docs(audit): addendum on bare lausu launch bug and entry-point grammar
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 53. CI error collector — failure

- Run: [46083334627](https://github.com/AbdallahIsDev/Lausu/actions/runs/46083334627) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `8279d3f` — docs(audit): inventory the existing CLI and map the agent-CLI gap
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 54. Build installer — failure

- Run: [46082908823](https://github.com/AbdallahIsDev/Lausu/actions/runs/46082908823) (attempt 1)
- Event: push · Branch: main
- Commit: `8279d3f` — docs(audit): inventory the existing CLI and map the agent-CLI gap
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 55. Client CI — failure

- Run: [46082908684](https://github.com/AbdallahIsDev/Lausu/actions/runs/46082908684) (attempt 1)
- Event: push · Branch: main
- Commit: `8279d3f` — docs(audit): inventory the existing CLI and map the agent-CLI gap
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 56. CI error collector — failure

- Run: [46077844395](https://github.com/AbdallahIsDev/Lausu/actions/runs/46077844395) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 57. CI error collector — failure

- Run: [46077491641](https://github.com/AbdallahIsDev/Lausu/actions/runs/46077491641) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 58. CI error collector — failure

- Run: [46076674207](https://github.com/AbdallahIsDev/Lausu/actions/runs/46076674207) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 59. Build installer — failure

- Run: [46076209959](https://github.com/AbdallahIsDev/Lausu/actions/runs/46076209959) (attempt 1)
- Event: push · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 60. Build Linux — failure

- Run: [46076209904](https://github.com/AbdallahIsDev/Lausu/actions/runs/46076209904) (attempt 1)
- Event: push · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 61. Client CI — failure

- Run: [46076209901](https://github.com/AbdallahIsDev/Lausu/actions/runs/46076209901) (attempt 1)
- Event: push · Branch: main
- Commit: `38bc7d8` — fix(types): avoid reusing the provider variable with two types in tray label
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 62. CI error collector — failure

- Run: [46060018252](https://github.com/AbdallahIsDev/Lausu/actions/runs/46060018252) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 63. CI error collector — failure

- Run: [46059971576](https://github.com/AbdallahIsDev/Lausu/actions/runs/46059971576) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 64. CI error collector — failure

- Run: [46059124661](https://github.com/AbdallahIsDev/Lausu/actions/runs/46059124661) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 65. Build installer — failure

- Run: [46058429565](https://github.com/AbdallahIsDev/Lausu/actions/runs/46058429565) (attempt 1)
- Event: push · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 66. Client CI — failure

- Run: [46058429506](https://github.com/AbdallahIsDev/Lausu/actions/runs/46058429506) (attempt 1)
- Event: push · Branch: main
- Commit: `4d43c8d` — docs(plugins): record Claude hidden-span capture, stale-draft finding and quiet polling
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

### 67. CI error collector — failure

- Run: [46042557783](https://github.com/AbdallahIsDev/Lausu/actions/runs/46042557783) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `d7b509f` — docs(lifecycle): record live verification, fixes and honest UNVERIFIED list
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other

- Error excerpt:

```text
(no job log available)
```

## Resolved recently

### 1. CI error collector — failure

- Run: [46219342118](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219342118) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `b650e63` — chore: reconcile pending workspace docs and renderer edits
- Job: Collect CI failures into ci-reports · Leg: ubuntu-22.04
- Step: Generate report from main sources
- Category: other
- Fixed by: [46219776078](https://github.com/AbdallahIsDev/Lausu/actions/runs/46219776078) (success)

- Error excerpt:

```text
(job log unavailable: HTTP 403)
```

### 2. CI error collector — failure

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

### 3. CodeQL — failure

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

### 4. CI error collector — failure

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

### 5. CI error collector — failure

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

### 6. CI error collector — failure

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

### 7. CI error collector — failure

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

### 8. CI error collector — failure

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

### 9. CI error collector — failure

- Run: [45897148493](https://github.com/AbdallahIsDev/Lausu/actions/runs/45897148493) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `428685a` — docs(research): fake-audio and real-path evidence for partial recovery
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45897162803](https://github.com/AbdallahIsDev/Lausu/actions/runs/45897162803) (success)

- Error excerpt:

```text
(no job log available)
```

### 10. CI error collector — failure

- Run: [45890684313](https://github.com/AbdallahIsDev/Lausu/actions/runs/45890684313) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `ff210f6` — docs(research): partial dictation recovery feasibility
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45892158798](https://github.com/AbdallahIsDev/Lausu/actions/runs/45892158798) (success)

- Error excerpt:

```text
(no job log available)
```

### 11. CI error collector — failure

- Run: [45870119710](https://github.com/AbdallahIsDev/Lausu/actions/runs/45870119710) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `a049b33` — fix(plugins): skip stop POST into a missing tab and drop expected traceback
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45875702162](https://github.com/AbdallahIsDev/Lausu/actions/runs/45875702162) (success)

- Error excerpt:

```text
(no job log available)
```

### 12. CI error collector — failure

- Run: [45865840634](https://github.com/AbdallahIsDev/Lausu/actions/runs/45865840634) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `58e973c` — fix(imports): break the security/registry cycle with a legacy-id constants module
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45867530583](https://github.com/AbdallahIsDev/Lausu/actions/runs/45867530583) (success)

- Error excerpt:

```text
(no job log available)
```

### 13. CI error collector — failure

- Run: [45861147074](https://github.com/AbdallahIsDev/Lausu/actions/runs/45861147074) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `f989c88` — test(client): pin worker-backed ASR hidden imports in the spec
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45862493012](https://github.com/AbdallahIsDev/Lausu/actions/runs/45862493012) (success)

- Error excerpt:

```text
(no job log available)
```

### 14. CI error collector — failure

- Run: [45858329686](https://github.com/AbdallahIsDev/Lausu/actions/runs/45858329686) (attempt 1)
- Event: workflow_run · Branch: main
- Commit: `d70a14e` — docs(plugins): record live evidence and honest edge-case statuses
- Job: (job details unavailable) · Leg: n/a
- Step: 
- Category: other
- Fixed by: [45858621575](https://github.com/AbdallahIsDev/Lausu/actions/runs/45858621575) (success)

- Error excerpt:

```text
(no job log available)
```
