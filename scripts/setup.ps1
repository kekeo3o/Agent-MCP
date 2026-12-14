param([string]$BootstrapPython = "python")
$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:UV_CACHE_DIR = Join-Path $projectRoot ".cache/uv"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $projectRoot ".python"
$uvPath = Join-Path $projectRoot ".bootstrap/bin/uv.exe"
if (-not (Test-Path -LiteralPath $uvPath)) {
    & $BootstrapPython -m pip install --target (Join-Path $projectRoot ".bootstrap") uv==0.9.13
    if ($LASTEXITCODE -ne 0) { throw "uv bootstrap failed" }
}
& $uvPath python install 3.11.14 --no-bin --no-registry
if ($LASTEXITCODE -ne 0) { throw "Python installation failed" }
if (-not (Test-Path -LiteralPath ".venv/Scripts/python.exe")) {
    & $uvPath venv --python 3.11.14 .venv
    if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed" }
}
& $uvPath pip sync requirements.lock.txt --python .venv/Scripts/python.exe
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
& $uvPath pip install --python .venv/Scripts/python.exe --no-deps --no-build-isolation -e .
if ($LASTEXITCODE -ne 0) { throw "Project installation failed" }
& ./.venv/Scripts/python.exe -m pytest tests/test_mcp.py -q
if ($LASTEXITCODE -ne 0) { throw "MCP integration test failed" }
Write-Host "Ready: ./.venv/Scripts/python.exe -m mcp_security_lab demo"
