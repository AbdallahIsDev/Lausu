# Runtime-pack workflow notes

## scope

`targets` is the single cost switch. `prepare` resolves its slugs into matrix
rows for `build-worker`, a triple list for `build-pack`, and a label list used
in publish/verify error messages. `build-worker` cannot consume a job output
for its matrix because GitHub resolves `strategy.matrix` before any job runs;
that is why the same `rows` value is reconstructed there from the slugs.

`matrix` is NOT a legal context inside `jobs.<id>.if` (workflow validation
fails with zero jobs and no logs), so leg selection lives only in the matrix
built by `prepare` — never in a job-level `if:`. Every row of that matrix is a
selected triple; an all-skipped matrix would silently skip `build-pack` and
`publish`. macOS/Linux leg definitions are kept in `LEGS` and come back when
their slug is listed in `targets`.

## legs

`LEGS` maps slug -> (runner, triple, arch, freeze script). It is the only place
a platform leg is defined; adding a leg needs no duplicated matrix. Windows is
the default because it is the only platform with the real-machine
download-install-verify acceptance path (ADR-0024 Step 8).

## retry

The worker onefile is the only expensive output. `build-worker` uploads it as
`worker-exe-<triple>` with 7-day retention; `build-pack` downloads it and
re-asserts the 200 MB gate before assembly. A failure in assemble/manifest/
publish/verify is retried with "Re-run failed jobs" (all-jobs unchecked) and
reuses that artifact instead of paying for another ~1h47m Nuitka freeze. If the
artifact has expired, re-dispatch with the same inputs.
