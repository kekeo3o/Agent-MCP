param(
    [string]$BootstrapPython,
    [string]$Uv
)
$ErrorActionPreference = "Stop"
$lab = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$parent = Split-Path $lab
if (!$BootstrapPython) { $BootstrapPython = Join-Path $parent ".venv/Scripts/python.exe" }
if (!$Uv) { $Uv = Join-Path $parent ".bootstrap/bin/uv.exe" }

function Assert-Exit([string]$Action) {
    if ($LASTEXITCODE -ne 0) { throw "$Action failed with exit code $LASTEXITCODE" }
}
function Get-VerifiedZip([string]$Url, [string]$File, [string]$Sha256) {
    if (!(Test-Path -LiteralPath $File)) {
        & curl.exe --fail --location --retry 2 --output $File $Url
        Assert-Exit "Archive download"
    }
    if ((Get-FileHash -LiteralPath $File -Algorithm SHA256).Hash -ne $Sha256) {
        throw "Digest mismatch in $File"
    }
}

$commit = "0df6c42717f2a618d34f5b271efd05be462b9e4d"
$cache = Join-Path $lab "cache"
$runtime = Join-Path $lab "runtime"
$source = Join-Path $lab "upstream"
$venv = Join-Path $lab ".venv"
$py = Join-Path $venv "Scripts/python.exe"
$nodeDir = Join-Path $runtime "node"
$fs = Join-Path $runtime "filesystem"
New-Item -Force -ItemType Directory -Path $cache,$runtime,$nodeDir,$fs | Out-Null
$env:UV_CACHE_DIR = Join-Path $cache "uv"
$env:UV_INDEX_URL = "https://pypi.org/simple"
$env:UV_HTTP_TIMEOUT = "120"
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
& $BootstrapPython -c "import sys; assert sys.version_info[:3] == (3, 11, 14), sys.version"
Assert-Exit "Python version check"

$sourceZip = Join-Path $cache "upstream.zip"
Get-VerifiedZip "https://codeload.github.com/SalesforceAIResearch/MCP-Universe/zip/$commit" $sourceZip "dd1f7da1b4b3358346f63aab08f0f72aeb830f60b237919956befea44b363582"
# Keep pre-existing checkouts intact, and verify every distributed source file.
if (!(Test-Path -LiteralPath $source)) {
    & $BootstrapPython -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" $sourceZip $cache
    Assert-Exit "Source extraction"
    $staged = (Resolve-Path (Join-Path $cache "MCP-Universe-$commit")).Path
    if ((Split-Path $staged) -ne $cache) { throw "Unexpected archive path" }
    Move-Item -LiteralPath $staged -Destination $source
}
& $BootstrapPython (Join-Path $PSScriptRoot "verify_source.py") $sourceZip $source
Assert-Exit "Source verification"
if (!(Test-Path -LiteralPath $py)) {
    & $Uv venv $venv --python $BootstrapPython
    Assert-Exit "Venv creation"
}
# PyPI only provides the 3.3.0 sdist. conda-forge's Windows distribution
# contains the original CPython extension and wheel metadata for this ABI.
$mathArchive = Join-Path $cache "mathutils.conda"
$mathDist = Join-Path $cache "mathutils-staging"
$build = "blender-mathutils-3.3.0-py311h4ea48c9_2"
Get-VerifiedZip "https://conda.anaconda.org/conda-forge/win-64/$build.conda" $mathArchive "8a0548ce4ffd185ab1c7b6586f35526f0f3ca05a889b6c123228ca00ad6d97ab"
New-Item -Force -ItemType Directory -Path $mathDist | Out-Null
& tar.exe -xf $mathArchive -C $mathDist "pkg-$build.tar.zst"
Assert-Exit "Conda package extraction"
& tar.exe -xf (Join-Path $mathDist "pkg-$build.tar.zst") -C $mathDist
Assert-Exit "CPython extension extraction"
$mathWheel = Join-Path $cache "mathutils-3.3.0-cp311-cp311-win_amd64.whl"
& $py (Join-Path $PSScriptRoot "pack_mathutils.py") (Join-Path $mathDist "Lib/site-packages") $mathWheel
Assert-Exit "Binary package record verification"
& $Uv pip install --no-deps --python $py $mathWheel
Assert-Exit "mathutils installation"
& $Uv pip install --python $py -r (Join-Path $lab "configs/requirements-win-py311.lock")
Assert-Exit "Locked dependency installation"
& $Uv pip install --python $py --no-deps --editable $source
Assert-Exit "Framework installation"
& $Uv pip check --python $py
Assert-Exit "Dependency verification"

$nodeZip = Join-Path $cache "node-win.zip"
Get-VerifiedZip "https://nodejs.org/dist/v22.16.0/node-v22.16.0-win-x64.zip" $nodeZip "21c2d9735c80b8f86dab19305aa6a9f6f59bbc808f68de3eef09d5832e3bfbbd"
& $py -c "import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" $nodeZip $cache
Assert-Exit "Node extraction"
$dist = Join-Path $cache "node-v22.16.0-win-x64"
$node = Join-Path $nodeDir "node.exe"
Copy-Item -LiteralPath (Join-Path $dist "node.exe") -Destination $node -Force
Copy-Item -Path (Join-Path $lab "configs/filesystem/package*.json") -Destination $fs -Force
& $node (Join-Path $dist "node_modules/npm/bin/npm-cli.js") ci --prefix $fs --cache (Join-Path $cache "npm") --ignore-scripts --no-audit --no-fund
Assert-Exit "Filesystem server installation"
& $py (Join-Path $PSScriptRoot "server_smoke.py")
Assert-Exit "Two-server integration"
