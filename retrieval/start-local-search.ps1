$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$localCredential = Join-Path $backend 'local-assets/llm-credential.dpapi'
$previousKey = $env:SKILLRET_LLM_API_KEY

Push-Location $backend
try {
    if (-not $previousKey -and (Test-Path -LiteralPath $localCredential)) {
        $secureKey = Get-Content -Raw -LiteralPath $localCredential | ConvertTo-SecureString
        $env:SKILLRET_LLM_API_KEY = [Net.NetworkCredential]::new('', $secureKey).Password
    }
    & '.venv/Scripts/python.exe' -u 'retrieval/retrieval_demo.py'
    if ($LASTEXITCODE -ne 0) {
        throw "SkillRet 检索服务退出，代码 $LASTEXITCODE"
    }
} finally {
    $env:SKILLRET_LLM_API_KEY = $previousKey
    Pop-Location
}
