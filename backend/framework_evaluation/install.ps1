param(
    [string]$PythonExe = "python"
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$command = Get-Command $PythonExe -ErrorAction SilentlyContinue
if ($command) {
    $python = $command.Source
} elseif (Test-Path $PythonExe) {
    $python = (Resolve-Path $PythonExe).Path
} else {
    throw "Python executable not found: $PythonExe"
}
$version = & $python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($version -ne "3.12") {
    throw "Evaluation environments require Python 3.12; found $version"
}

$environments = @(
    @{ Name = "microsoft_agent_framework"; Requirements = "requirements-microsoft-agent-framework.txt" },
    @{ Name = "crewai"; Requirements = "requirements-crewai.txt" },
    @{ Name = "autogen"; Requirements = "requirements-autogen.txt" }
)

foreach ($environment in $environments) {
    $path = Join-Path (Join-Path $root ".venvs") $environment.Name
    if (-not (Test-Path $path)) {
        & $python -m venv $path
    }
    $interpreter = Join-Path $path "Scripts\python.exe"
    & $interpreter -m pip install -r (Join-Path $root $environment.Requirements)
    if ($LASTEXITCODE -ne 0) {
        throw "Dependency installation failed for $($environment.Name)"
    }
    & $interpreter -m pip check
    if ($LASTEXITCODE -ne 0) {
        throw "Dependency consistency check failed for $($environment.Name)"
    }
}
