param(
    [string] $Python = "C:\tools\pybs\python\python.exe",
    [switch] $CheckOnly
)

$ErrorActionPreference = "Stop"

# ONE install mechanism shared by every Windows freeze job. Every native
# command checks $LASTEXITCODE: pwsh does not fail a step on a native
# non-zero exit by itself, which let a failed hash-locked pip call hide
# behind later successful installs (Build Windows run 46317319141).
function Invoke-Python {
    param([string[]] $Arguments)
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed (exit $LASTEXITCODE): $Python $($Arguments -join ' ')"
    }
}

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Build Python not found: $Python"
}

if (-not $CheckOnly) {
    Invoke-Python @("-m", "pip", "install", "--upgrade", "--no-warn-script-location", "pip")
    # Hash-locked base deps. --no-deps is REQUIRED: the retired PyAV stack
    # was removed from the lock, so audiolab's unpinned transitive dependency
    # would make --require-hashes abort and install NOTHING (Build Windows
    # run 46317319141). Every package the app uses is in the lock; the native
    # RNNoise DLL comes from the pinned pyrnnoise wheel itself.
    Invoke-Python @("-m", "pip", "install", "--no-warn-script-location", "--no-deps", "--require-hashes", "-r", "requirements-lock.txt")
    # Project itself (no dependency resolution: versions come from the lock).
    Invoke-Python @("-m", "pip", "install", "--no-warn-script-location", "--no-deps", "-e", ".[dev,test]")
    # Freeze helpers; pinned to the versions proven by the successful
    # runtime-pack build-worker freeze.
    Invoke-Python @("-m", "pip", "install", "--no-warn-script-location", "nuitka==2.8.10", "zstandard==0.25.0", "ordered-set==4.1.0")
}

Invoke-Python @("scripts/build/check_pybs_env.py")
