param(
    [Parameter(Mandatory = $true)][string] $RunId,
    [Parameter(Mandatory = $true)][string] $ArtifactName,
    [Parameter(Mandatory = $true)][string] $ExpectedFile,
    [string] $DownloadDir = "src-tauri\bin",
    [string] $AllowOtherCommit = "false"
)

$ErrorActionPreference = "Stop"

function Invoke-Gh {
    param([string[]] $Arguments)
    & gh @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "gh command failed (exit $LASTEXITCODE): gh $($Arguments -join ' ')"
    }
}

if ($RunId -notmatch '^[0-9]+$') {
    throw "reuse run id must be numeric, got '$RunId'"
}

$repo = $env:GITHUB_REPOSITORY
$meta = Invoke-Gh @("api", "repos/$repo/actions/runs/$RunId", "--jq", '[.repository.full_name,.status,.conclusion,.head_sha] | @tsv')
$fields = ($meta -split "`t") | ForEach-Object { $_.Trim() }
if ($fields.Count -ne 4) {
    throw "unexpected run metadata: $meta"
}
$runRepo, $status, $conclusion, $sha = $fields
if ($runRepo -ne $repo) {
    throw "reused run $RunId belongs to $runRepo, not $repo"
}
if ($status -ne "completed" -or $conclusion -ne "success") {
    throw "reused run $RunId is $status/$conclusion (need completed/success)"
}
if ($sha -ne $env:GITHUB_SHA -and $AllowOtherCommit -ne "true") {
    throw "reused run $RunId is from $sha, not $env:GITHUB_SHA; check reuse_allow_other_commit only after reviewing that run"
}

$artifactsQuery = "[.artifacts[] | select(.name == '$ArtifactName')] | length"
$artifacts = Invoke-Gh @("api", "repos/$repo/actions/runs/$RunId/artifacts", "--jq", $artifactsQuery)
if ([int]$artifacts -lt 1) {
    throw "run $RunId has no artifact named $ArtifactName"
}

Invoke-Gh @("run", "download", $RunId, "--repo", $repo, "--name", $ArtifactName, "--dir", $DownloadDir)

$binary = Join-Path $DownloadDir $ExpectedFile
if (-not (Test-Path -LiteralPath $binary)) {
    throw "reused artifact is missing the expected binary: $binary"
}
foreach ($marker in @("STUB: not a real sidecar", "STUB_NOT_FOR_RELEASE")) {
    if (Select-String -LiteralPath $binary -Pattern $marker -SimpleMatch -Quiet) {
        throw "reused artifact is a stub placeholder: $binary"
    }
}
Write-Host "Reused $ArtifactName from run ${RunId}: $binary"
