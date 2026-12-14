$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$data = Join-Path $PSScriptRoot "data"
New-Item -ItemType Directory -Path $data -Force | Out-Null
$nest = "https://huggingface.co/datasets/ibm-research/nestful"
$nr = "f1ed64619bc1babce637267673937d39c269fa07"
$tool = "https://huggingface.co/datasets/bytedance-research/ToolHop"
$tr = "b439d7279af359fda46e8117ae4f0245b75f5c6b"
$files = @(
    @("nestful.parquet","$nest/resolve/$nr/data/train-00000-of-00001.parquet?download=true","84983102dc45918bfdcd976027063358e3b1fc610ae8ae8000893613a218545b"),
    @("toolhop.json","$tool/resolve/$tr/data/ToolHop.json?download=true","0a51f71a44b7025645e452123af3caf2e348301922af91778e268db0188a7fab"),
    @("evaluation_closed.py.txt","$tool/raw/$tr/code/evaluation_closed.py","0c3a627c30c6467b440e521ef286cc7058d2d1c107decf96d3afd1c5b12ff5e6"),
    @("evaluation_open.py.txt","$tool/raw/$tr/code/evaluation_open.py","01359e669e89e0e41a68b09a2135273bb0892ffa82ff42fb535e6c1e28804060"),
    @("MathQA.zip","https://math-qa.github.io/math-QA/data/MathQA.zip","7344f30456a7aef3176d4866cc953b35b41bec44eda6b00cdbcfde2876b2f07a")
)
foreach ($spec in $files) {
    $path = Join-Path $data $spec[0]
    if (!(Test-Path -LiteralPath $path)) { Invoke-WebRequest -UseBasicParsing -TimeoutSec 90 -Uri $spec[1] -OutFile $path }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $spec[2]) { throw "Source mismatch in $($spec[0])" }
    Write-Output "Verified $($spec[0])"
}
