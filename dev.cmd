@echo off
rem Start local API (8000) + web (5174):  dev            (double-click works too)
rem Open a page directly:                  dev /recommend
rem Stop both:                             dev stop
setlocal
set "PS=powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\dev.ps1""
if /I "%~1"=="stop" (
  %PS% -Stop
) else if "%~1"=="" (
  %PS%
) else (
  %PS% -Path "%~1"
)
if "%~1"=="" pause
