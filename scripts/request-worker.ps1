# 요청 단위 YouTube 수집 worker(backfill_requested_utawaku.py)를 이 PC에서 시작·조회·중지합니다.
# 대기 작업은 DB에 있으므로 다른 PC에서 같은 request_run으로 시작하면 이어서 처리합니다.
# 두 PC에서 동시에 실행해도 작업은 한 번에 하나만 선점되어 중복 처리되지 않습니다.
#
#   .\scripts\request-worker.ps1              # 숨김 실행 시작(이미 실행 중이면 건너뜀)
#   .\scripts\request-worker.ps1 -Action status
#   .\scripts\request-worker.ps1 -Action stop
#   .\scripts\request-worker.ps1 -Action foreground   # 현재 창에서 실행(Ctrl+C로 중지)
#
# 필요: 프로젝트 .venv, .env의 DATABASE_URL·YOUTUBE_API_KEY·OPENAI_API_KEY.
# 전역 .env의 RUNTIME_CUTOVER_ENABLED/AGENT_ENABLED는 바꾸지 않고 worker 프로세스에만 켭니다.

param(
    [ValidateSet('start', 'status', 'stop', 'foreground')]
    [string]$Action = 'start',
    [string]$RequestRun = 'requested-channels-2026-12-02'
)

$ErrorActionPreference = 'Stop'
if ($RequestRun -notmatch '^[A-Za-z0-9._-]{1,80}$') { throw "Invalid request run label." }
$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$script = 'scripts/backfill_requested_utawaku.py'
$logDir = Join-Path $projectRoot '.tmp'
$stdout = Join-Path $logDir "$RequestRun-worker.stdout.log"
$stderr = Join-Path $logDir "$RequestRun-worker.stderr.log"

if (-not (Test-Path -LiteralPath $python)) { throw "Prepare the project .venv first; see README.md." }
$envFile = Join-Path $projectRoot '.env'
foreach ($name in 'DATABASE_URL', 'YOUTUBE_API_KEY', 'OPENAI_API_KEY') {
    $inFile = (Test-Path -LiteralPath $envFile) -and (Select-String -LiteralPath $envFile -Pattern "^\s*$name\s*=\s*\S" -Quiet)
    if (-not $inFile -and -not [Environment]::GetEnvironmentVariable($name)) { throw "$name is not set in .env or the environment." }
}

function Get-Worker {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*backfill_requested_utawaku.py*worker*--request-run $RequestRun*" }
}

function Show-Status {
    Push-Location $projectRoot
    try { & $python $script status --request-run $RequestRun } finally { Pop-Location }
    $running = @(Get-Worker)
    if ($running.Count) { "worker running on this PC: PID $($running.ProcessId -join ', ')" } else { 'worker not running on this PC' }
}

switch ($Action) {
    'status' { Show-Status }
    'stop' {
        $running = @(Get-Worker)
        # A job interrupted mid-run is released when its 90s lease expires and is retried.
        foreach ($p in $running) { Stop-Process -Id $p.ProcessId -Force }
        "stopped: $($running.Count)"
    }
    default {
        if (@(Get-Worker).Count) { 'worker already running on this PC'; Show-Status; return }
        $env:RUNTIME_CUTOVER_ENABLED = 'true'
        $env:AGENT_ENABLED = 'true'
        $env:PYTHONIOENCODING = 'utf-8'
        $arguments = @($script, 'worker', '--request-run', $RequestRun)
        if ($Action -eq 'foreground') {
            Push-Location $projectRoot
            try { & $python @arguments } finally { Pop-Location }
        } else {
            New-Item -ItemType Directory -Force -Path $logDir | Out-Null
            Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $projectRoot -WindowStyle Hidden `
                -RedirectStandardOutput $stdout -RedirectStandardError $stderr
            Start-Sleep -Seconds 5
            Show-Status
            "logs: $stdout"
        }
    }
}
