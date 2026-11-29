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

## reuse-worker-run-id

A new dispatch may set `reuse_worker_run_id` to an earlier run id. `build-worker`
then validates that run (same repository, `completed/success`, artifact
`worker-exe-<triple>` present, and `head_sha == github.sha`) and downloads its
worker with `gh run download` instead of repeating the Nuitka freeze. Every
gate after the freeze — stub marker, 200 MB size, signing, upload — still
runs. The input is OFF by default.

`reuse_worker_allow_other_commit` is a second, separate opt-in: a run from a
different commit is refused unless the owner checks it after reviewing that
run. No release, tag or git ref is ever deleted or force-updated by this path.

"Re-run failed jobs" does NOT use the new workflow file: GitHub reuses the
workflow definition from the original run's commit, so the new input is not
available there. Use a NEW Run workflow to reuse a worker after a workflow fix.

## rolling release

Both the versioned tag and the rolling `offline-pack` tag go through the same
publisher with the same asset set: manifest, checksums, `pack-<n>.zip`, and one
zip per selected triple. GitHub exposes a freshly created/published release by
tag with a short replication delay, so a `gh release upload` immediately after
`create`/`edit` can get HTTP 404. The publisher re-resolves the release by tag
before each attempt and retries a 404 a bounded number of times; a draft is
published in place with `gh release edit`, never deleted, and duplicate asset
paths are dropped before upload (`--clobber` replaces existing names).
