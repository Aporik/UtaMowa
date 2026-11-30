# 로컬 API(8000)와 조회 웹(5174)을 각각 보이는 PowerShell 창에서 실행하고 브라우저를 엽니다.
# 이미 포트를 사용 중인 서비스는 건너뜁니다. 종료: dev.cmd stop (또는 -Stop)
# 수집 worker·Discord 봇은 시작하지 않습니다(uvicorn 조회 API만).
param(
    [switch]$Stop,
    [switch]$NoBrowser,
    [string]$Path = '/'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$web = Join-Path $projectRoot 'web'

function Get-ListenerPid([int]$Port) {
    Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
}

function Stop-Port([int]$Port, [string]$Name) {
    $pids = @(Get-ListenerPid $Port)
    if (-not $pids) { Write-Host "$Name ($Port): 실행 중이 아님"; return }
    foreach ($id in $pids) {
        # uvicorn --reload / npm 은 자식 프로세스를 두므로 프로세스 트리째 종료한다.
        & taskkill.exe /PID $id /T /F | Out-Null
    }
    Write-Host "$Name ($Port): 종료"
}

if ($Stop) {
    Stop-Port 8000 'API'
    Stop-Port 5174 '웹'
    return
}

if (-not (Test-Path -LiteralPath $python)) {
    throw '.venv가 없습니다. README의 빠른 시작대로 가상환경을 먼저 만드세요.'
}
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.env'))) {
    Write-Warning '.env가 없습니다. DATABASE_URL이 설정되지 않으면 API 조회가 실패합니다.'
}

if (Get-ListenerPid 8000) {
    Write-Host 'API (8000): 이미 실행 중 — 건너뜀'
} else {
    $apiCommand = "`$Host.UI.RawUI.WindowTitle='UtaMowa API :8000'; Set-Location -LiteralPath '$projectRoot'; & '$python' -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
    Start-Process powershell.exe -ArgumentList '-NoExit', '-NoProfile', '-Command', $apiCommand
    Write-Host 'API (8000): 시작'
}

if (Get-ListenerPid 5174) {
    Write-Host '웹 (5174): 이미 실행 중 — 건너뜀'
} else {
    if (-not (Test-Path -LiteralPath (Join-Path $web 'node_modules'))) {
        Write-Host 'web/node_modules가 없어 npm install을 먼저 실행합니다...'
        Push-Location $web
        try { & npm.cmd install } finally { Pop-Location }
    }
    $webCommand = "`$Host.UI.RawUI.WindowTitle='UtaMowa Web :5174'; Set-Location -LiteralPath '$web'; npm.cmd run dev"
    Start-Process powershell.exe -ArgumentList '-NoExit', '-NoProfile', '-Command', $webCommand
    Write-Host '웹 (5174): 시작'
}

# 두 서버가 응답할 때까지 최대 60초 대기
$deadline = (Get-Date).AddSeconds(60)
$targets = @{ 'API' = 'http://127.0.0.1:8000/health'; '웹' = 'http://127.0.0.1:5174/@vite/client' }  # localhost는 IPv6를 먼저 시도해 느림
$ready = @{}
while ($ready.Count -lt $targets.Count -and (Get-Date) -lt $deadline) {
    foreach ($name in $targets.Keys) {
        if ($ready.ContainsKey($name)) { continue }
        try {
            Invoke-WebRequest -Uri $targets[$name] -UseBasicParsing -TimeoutSec 2 | Out-Null
            $ready[$name] = $true
            Write-Host "$name 준비 완료"
        } catch { }
    }
    if ($ready.Count -lt $targets.Count) { Start-Sleep -Milliseconds 700 }
}
foreach ($name in $targets.Keys) {
    if (-not $ready.ContainsKey($name)) { Write-Warning "$name 이(가) 60초 안에 응답하지 않았습니다. 해당 창의 로그를 확인하세요." }
}

$url = 'http://localhost:5174' + $Path
Write-Host ''
Write-Host "웹:  $url"
Write-Host 'API: http://127.0.0.1:8000/docs'
Write-Host '종료: dev.cmd stop  (또는 각 창에서 Ctrl+C)'
if (-not $NoBrowser) { Start-Process $url }
