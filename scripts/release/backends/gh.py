"""``gh`` CLI backend: command builders, probes and the publish flow."""

from __future__ import annotations

import json
import logging
import subprocess
import time
from pathlib import Path

from ..result import PublishResult

log = logging.getLogger(__name__)

# GitHub exposes a freshly created (or just-published draft) release by tag
# with a short replication delay. Uploading in that window resolves a stale
# release id and gets HTTP 404. Re-resolve by tag and retry a bounded number
# of times; never delete a release to work around the race.
_sleep = time.sleep
_UPLOAD_ATTEMPTS = 3
_RETRY_DELAYS = (0.5, 1.0)


# ── gh CLI backend ──────────────────────────────────────────────────────


def build_gh_create_command(
    tag: str,
    *,
    repo: str,
    notes: str | None,
    notes_file: Path | None,
    draft: bool,
    prerelease: bool,
    target: str | None,
    title: str | None,
) -> list[str]:
    """Build the ``gh release create`` argv.

    The command creates the release WITHOUT assets, assets are uploaded
    in a separate ``gh release upload`` step so a partial asset upload
    can be retried without recreating the release.

    ``--generate-notes`` is intentionally NOT used, the caller passes
    explicit ``--notes`` / ``--notes-file`` so the release notes are
    deterministic (GitHub's auto-generated notes include commit titles
    that may leak internal context).
    """
    cmd: list[str] = [
        "gh",
        "release",
        "create",
        tag,
        "--repo",
        repo,
    ]
    if draft:
        cmd.append("--draft")
    if prerelease:
        cmd.append("--prerelease")
    if target:
        cmd.extend(["--target", target])
    if title:
        cmd.extend(["--title", title])
    if notes_file is not None:
        cmd.extend(["--notes-file", str(notes_file)])
    elif notes is not None:
        cmd.extend(["--notes", notes])
    else:
        # No notes: use an empty string so GitHub doesn't auto-generate.
        cmd.extend(["--notes", ""])
    return cmd


def build_gh_upload_command(
    tag: str,
    assets: list[Path],
    *,
    repo: str,
    clobber: bool = True,
) -> list[str]:
    """Build the ``gh release upload`` argv.

    ``--clobber`` replaces existing assets with the same name (idempotent
    re-run). Without it, ``gh release upload`` fails on the first
    duplicate asset name.
    """
    cmd: list[str] = [
        "gh",
        "release",
        "upload",
        tag,
        *[str(a) for a in assets],
        "--repo",
        repo,
    ]
    if clobber:
        cmd.append("--clobber")
    return cmd


def run_gh(cmd: list[str], *, runner: callable | None = None) -> subprocess.CompletedProcess:
    """Run a ``gh`` command, returning the completed process.

    ``runner`` is injectable for testing (defaults to
    :func:`subprocess.run`). Tests substitute a fake to avoid spawning
    ``gh``.
    """
    if runner is None:
        runner = subprocess.run  # type: ignore[assignment]
    return runner(cmd, capture_output=True, text=True, timeout=300)  # type: ignore[call-arg]


def gh_release_exists(tag: str, *, repo: str, runner: callable | None = None) -> bool:
    """Return True if a release with *tag* already exists.

    Uses ``gh release view``: exit 0 means the release exists, non-zero
    means it doesn't (or ``gh`` failed).
    """
    cmd = ["gh", "release", "view", tag, "--repo", repo]
    result = run_gh(cmd, runner=runner)
    return result.returncode == 0


def gh_release_url(tag: str, *, repo: str, runner: callable | None = None) -> str | None:
    """Return the GitHub release URL for *tag*, or ``None`` if it can't be resolved."""
    cmd = ["gh", "release", "view", tag, "--repo", repo, "--json", "url", "--jq", ".url"]
    result = run_gh(cmd, runner=runner)
    if result.returncode != 0:
        return None
    url = result.stdout.strip()
    return url or None


def _release_state(tag: str, *, repo: str, gh_cli: str, runner: callable | None) -> dict | None:
    """Resolve the release by tag; ``None`` means not-yet-visible/missing."""
    cmd = [gh_cli, "release", "view", tag, "--repo", repo, "--json", "isDraft,isPrerelease,databaseId"]
    result = run_gh(cmd, runner=runner)
    if result.returncode != 0:
        return None
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _not_found(result: subprocess.CompletedProcess) -> bool:
    text = f"{result.stdout} {result.stderr}".lower()
    return "404" in text or "not found" in text or "not selectable" in text


def _set_release_state(
    tag: str,
    *,
    repo: str,
    gh_cli: str,
    runner: callable | None,
    prerelease: bool,
) -> str | None:
    """Publish an existing draft / align the prerelease flag in place."""
    args = [gh_cli, "release", "edit", tag, "--repo", repo, "--draft=false"]
    args.append("--prerelease" if prerelease else "--prerelease=false")
    result = run_gh(args, runner=runner)
    if result.returncode != 0:
        return f"gh release edit failed (exit {result.returncode}): {result.stderr.strip()}"
    return None


def _publish_via_gh(
    tag: str,
    assets: list[Path],
    *,
    repo: str,
    notes: str | None,
    notes_file: Path | None,
    draft: bool,
    prerelease: bool,
    target: str | None,
    title: str | None,
    gh_cli: str,
    runner: callable | None,
) -> PublishResult:
    """Publish via the ``gh`` CLI backend, idempotently.

    The rolling tag is published on every run. GitHub can take a moment to
    expose a freshly created (or just-published draft) release by tag, so
    every upload attempt re-resolves the tag and a 404 gets a bounded retry.
    No release or tag is ever deleted; existing assets are replaced with
    ``--clobber``.
    """
    state = _release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner)
    if state is None:
        cmd = build_gh_create_command(
            tag,
            repo=repo,
            notes=notes,
            notes_file=notes_file,
            # A release that must be downloadable is never created as draft.
            draft=False,
            prerelease=prerelease,
            target=target,
            title=title,
        )
        cmd[0] = gh_cli
        created = run_gh(cmd, runner=runner)
        # "already_exists" (422) means the tag has a release that is not
        # visible yet. Publish it in place instead of failing or deleting.
        if (
            created.returncode != 0
            and not _not_found(created)
            and "already" not in f"{created.stdout} {created.stderr}".lower()
        ):
            return PublishResult(
                success=False,
                tag=tag,
                errors=[f"gh release create failed (exit {created.returncode}): {created.stderr.strip()}"],
                backend="gh",
            )
        state = _release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner)
        if state is None and "already" in f"{created.stdout} {created.stderr}".lower():
            # The tag has a release (often a draft) that is not visible by
            # tag yet. Publish it in place; no delete, no force-push.
            error = _set_release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner, prerelease=prerelease)
            if error:
                return PublishResult(success=False, tag=tag, errors=[error], backend="gh")
            state = _release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner)

    if state and (
        state.get("isDraft") is True
        or (state.get("isPrerelease") is not None and state.get("isPrerelease") != prerelease)
    ):
        error = _set_release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner, prerelease=prerelease)
        if error:
            return PublishResult(success=False, tag=tag, errors=[error], backend="gh")

    upload_cmd = build_gh_upload_command(tag, assets, repo=repo, clobber=True)
    upload_cmd[0] = gh_cli
    last_error: str | None = None
    for attempt in range(_UPLOAD_ATTEMPTS):
        # Re-resolve by tag on EVERY attempt: the id behind a rolling tag can
        # change between a create/edit and the first upload (replication lag).
        current = _release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner)
        if current and current.get("isDraft"):
            error = _set_release_state(tag, repo=repo, gh_cli=gh_cli, runner=runner, prerelease=prerelease)
            if error:
                return PublishResult(success=False, tag=tag, errors=[error], backend="gh")
        upload = run_gh(upload_cmd, runner=runner)
        if upload.returncode == 0:
            return PublishResult(
                success=True,
                tag=tag,
                release_url=gh_release_url(tag, repo=repo, runner=runner),
                uploaded=[a.name for a in assets],
                backend="gh",
            )
        last_error = f"gh release upload failed (exit {upload.returncode}): {upload.stderr.strip()}"
        if not _not_found(upload) or attempt == _UPLOAD_ATTEMPTS - 1:
            break
        _sleep(_RETRY_DELAYS[attempt] if attempt < len(_RETRY_DELAYS) else _RETRY_DELAYS[-1])

    return PublishResult(
        success=False,
        tag=tag,
        release_url=gh_release_url(tag, repo=repo, runner=runner),
        errors=[last_error or "gh release upload failed"],
        backend="gh",
    )


__all__ = [
    "_publish_via_gh",
    "build_gh_create_command",
    "build_gh_upload_command",
    "gh_release_exists",
    "gh_release_url",
    "run_gh",
]
