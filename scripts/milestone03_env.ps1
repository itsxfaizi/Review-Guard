param([Parameter(ValueFromRemainingArguments=$true)][string[]]$PythonArgs)
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$env:HF_HOME = Join-Path $root 'artifacts\cache\huggingface'
$env:HF_HUB_CACHE = Join-Path $env:HF_HOME 'hub'
$env:PIP_CACHE_DIR = Join-Path $root 'artifacts\cache\pip'
$env:TEMP = Join-Path $root 'artifacts\tmp'
$env:TMP = $env:TEMP
@($env:HF_HOME,$env:HF_HUB_CACHE,$env:PIP_CACHE_DIR,$env:TEMP) | ForEach-Object { New-Item -ItemType Directory -Force $_ | Out-Null }
$python = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw "Project interpreter missing: $python" }
if ($PythonArgs.Count -eq 0) { & $python } else { & $python @PythonArgs }
exit $LASTEXITCODE
