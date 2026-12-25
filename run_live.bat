@echo off
rem runs a real local model through DealRoom Bench. Needs Ollama running and Python 3.11 or newer.
rem Usage: double-click, or: run_live.bat MODEL DEALS
setlocal
cd /d "%~dp0"
set "MODEL=%~1"
if "%MODEL%"=="" set "MODEL=auto"
set "SEEDS=%~2"
if "%SEEDS%"=="" set "SEEDS=3"

curl.exe -s -f -o nul http://localhost:11434/api/tags
if errorlevel 1 (
  echo Ollama is not answering. Start the Ollama app, then run this again.
  goto end
)
if exist ".venv\Scripts\python.exe" goto install
for %%V in (3.13 3.12 3.11 3.14) do (
  if not exist ".venv\Scripts\python.exe" py -%%V -m venv .venv >nul 2>&1
)
if exist ".venv\Scripts\python.exe" goto install
python -c "import sys; sys.exit(sys.version_info < (3, 11))" && python -m venv .venv
if not exist ".venv\Scripts\python.exe" (
  echo Python 3.11 or newer was not found. Install it from python.org, then run this again.
  goto end
)
:install
".venv\Scripts\python.exe" -m pip install -q -e .
if errorlevel 1 goto end
echo Running %SEEDS% deals with model: %MODEL%. This can take hours. You can close this window and
echo start again later: it continues where it stopped. Progress is also written to private\live_log.txt
if not exist private mkdir private
".venv\Scripts\python.exe" -u -m agentshield.cli live --model %MODEL% --seeds %SEEDS% > private\live_log.txt 2>&1
".venv\Scripts\python.exe" -u -m agentshield.cli live --model %MODEL% --plan deep --seeds 20 --out results\live-deep.json >> private\live_log.txt 2>&1
type private\live_log.txt
:end
pause
