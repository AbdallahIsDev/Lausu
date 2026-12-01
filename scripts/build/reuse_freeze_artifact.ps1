param(
    [Parameter(Mandatory = $true)][string] $RunId,
    [Parameter(Mandatory = $true)][string] $ArtifactName,
    [Parameter(Mandatory = $true)][string] $ExpectedFile,
    [string] $DownloadDir = "src-tauri\bin",
    [string] $AllowOtherCommit = "false",
    # Job that produces $ArtifactName. Empty = derived from the artifact name.
    # A run whose OVERALL conclusion is not success may still donate an
    # artifact when THIS job succeeded (a sibling job failing must not waste a
    # 25-minute freeze).
    [string] $ProducingJob = ""
)

$ErrorActionPreference = "Stop"

# Files whose change can alter a Nuitka freeze. Anything here makes a reused
# binary from another commit unprovable, so the script refuses instead of
# guessing. voice_typer/client is excluded on purpose: it holds no Python
# (verified: 0 *.py outside node_modules) and Nuitka only follows imports.
$FreezeInputPatterns = @(
    '^voice_typer/(?!client/)',
    '^pyproject\.toml$',
    '^requirements[^/]*\.txt$',
    '^scripts/build/',
    '^\.github/workflows/tauri-windows-build\.yml$'
)

function Invoke-GhText {
    param([string[]] $Arguments)
    $out = & gh @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "gh command failed (exit $LASTEXITCODE): gh $($Arguments -join ' ')"
    }
    return (($out | Out-String).Trim())
}

function Invoke-GhJson {
    param([string[]] $Arguments)
    $text = Invoke-GhText -Arguments $Arguments
    if ([string]::IsNullOrWhiteSpace($text)) {
        throw "gh returned no JSON: gh $($Arguments -join ' ')"
    }
    return ($text | ConvertFrom-Json)
}

function Get-PaginatedList {
    # `gh api` returns 30 items per page by default, so a run with more
    # artifacts than that silently looked empty. `--paginate --slurp` returns
    # ONE JSON array of page objects, so there is no page loop to get wrong
    # and no `&page=N` to quote through a shell.
    param(
        [Parameter(Mandatory = $true)][string] $Path,
        [Parameter(Mandatory = $true)][string] $Property
    )
    $pages = Invoke-GhJson -Arguments @("api", "--paginate", "--slurp", "$Path`?per_page=100")
    $items = @()
    foreach ($page in @($pages)) {
        $items += @($page.$Property)
    }
    return , $items
}

if ($RunId -notmatch '^[0-9]+$') {
    throw "reuse run id must be numeric, got '$RunId'"
}

$repo = $env:GITHUB_REPOSITORY
if ([string]::IsNullOrWhiteSpace($repo)) {
    throw "GITHUB_REPOSITORY is not set"
}

# 1. Run metadata. No --jq: jq only accepts double-quoted strings, and a
#    PowerShell double-quoted string cannot carry them without escaping, so
#    every interpolated jq expression was a quoting accident waiting to fail
#    on the runner (2026-12-01, run 46741378506).
$run = Invoke-GhJson -Arguments @("api", "repos/$repo/actions/runs/$RunId")
$runRepo = [string]$run.repository.full_name
$status = [string]$run.status
$conclusion = [string]$run.conclusion
$sha = [string]$run.head_sha

if ($runRepo -ne $repo) {
    throw "reused run $RunId belongs to $runRepo, not $repo"
}
if ($status -ne "completed") {
    throw "reused run $RunId is $status (need completed)"
}

# 2. Which job produced this artifact, and did THAT job succeed?
if ([string]::IsNullOrWhiteSpace($ProducingJob)) {
    $ProducingJob = switch ($ArtifactName) {
        "windows-sidecar-exe" { "build-sidecar-exe" }
        "windows-worker-exe" { "build-worker-exe" }
        default { "" }
    }
}
if ([string]::IsNullOrWhiteSpace($ProducingJob)) {
    throw "no producing job known for artifact '$ArtifactName'; pass -ProducingJob"
}

$jobs = Get-PaginatedList -Path "repos/$repo/actions/runs/$RunId/jobs" -Property "jobs"
$producing = @($jobs | Where-Object { $_.name -like "$ProducingJob*" })
if ($producing.Count -eq 0) {
    throw "run $RunId has no job named '$ProducingJob*'"
}
$producingOk = @($producing | Where-Object { $_.conclusion -eq "success" })
if ($producingOk.Count -eq 0) {
    throw "run $RunId concluded $conclusion and job '$ProducingJob*' did not succeed (need completed/success for that job)"
}
if ($conclusion -ne "success") {
    Write-Host "Run $RunId concluded '$conclusion', but job '$($producingOk[0].name)' succeeded; accepting its artifact."
}

# 3. The artifact must exist, match exactly, be fresh and non-empty.
$artifacts = Get-PaginatedList -Path "repos/$repo/actions/runs/$RunId/artifacts" -Property "artifacts"
$match = @($artifacts | Where-Object { $_.name -ceq $ArtifactName })
if ($match.Count -eq 0) {
    throw "run $RunId has no artifact named '$ArtifactName'"
}
$artifact = $match[0]
if ($artifact.expired -eq $true) {
    throw "artifact '$ArtifactName' from run $RunId is expired"
}
if ([int64]$artifact.size_in_bytes -le 0) {
    throw "artifact '$ArtifactName' from run $RunId is empty (size_in_bytes=$($artifact.size_in_bytes))"
}

# 4. Cross-commit reuse must be provably inert for the freeze inputs.
if ($sha -ne $env:GITHUB_SHA) {
    if ($AllowOtherCommit -ne "true") {
        throw "reused run $RunId is from $sha, not $env:GITHUB_SHA; check reuse_allow_other_commit only after reviewing that run"
    }
    $changed = @()
    if (-not $env:GITHUB_SHA) {
        throw "GITHUB_SHA is not set, so the diff from $sha cannot be checked; refusing to reuse"
    }
    $diffOut = & git diff --name-only $sha $env:GITHUB_SHA 2>$null
    if ($LASTEXITCODE -ne 0) {
        # Fail closed: an unreadable diff means the reuse cannot be proven inert.
        throw "cannot compute 'git diff --name-only ${sha} $($env:GITHUB_SHA)' (exit $LASTEXITCODE); refusing to reuse '$ArtifactName'"
    }
    $changed = @($diffOut | Where-Object { $_ })
    $touched = @($changed | Where-Object {
            $path = $_
            @($FreezeInputPatterns | Where-Object { $path -match $_ }).Count -gt 0
        })
    if ($touched.Count -gt 0) {
        $list = ($touched | Select-Object -First 20) -join ", "
        throw "refusing to reuse '$ArtifactName' from ${sha}: freeze inputs changed since that run ($list). Rebuild it instead."
    }
    Write-Host "Reuse from $sha accepted: no freeze input changed between $sha and $($env:GITHUB_SHA)."
}

# 5. Download, then the size and stub gates.
Invoke-GhText -Arguments @("run", "download", $RunId, "--repo", $repo, "--name", $ArtifactName, "--dir", $DownloadDir) | Out-Null

$binary = Join-Path $DownloadDir $ExpectedFile
if (-not (Test-Path -LiteralPath $binary)) {
    throw "reused artifact is missing the expected binary: $binary"
}
$sizeBytes = (Get-Item -LiteralPath $binary).Length
if ($sizeBytes -le 0) {
    throw "reused binary is empty: $binary"
}
foreach ($marker in @("STUB: not a real sidecar", "STUB_NOT_FOR_RELEASE")) {
    if (Select-String -LiteralPath $binary -Pattern $marker -SimpleMatch -Quiet) {
        throw "reused artifact is a stub placeholder: $binary"
    }
}
Write-Host "Reused $ArtifactName from run ${RunId} (sha $sha, $sizeBytes bytes): $binary"
