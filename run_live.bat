@echo off
rem Runs a real local model through the pilot. Needs Ollama running and Python 3.11 or newer.
rem Usage: double-click, or: run_live.bat MODEL REPEATS
setlocal
cd /d "%~dp0"
set "MODEL=%~1"
if "%MODEL%"=="" set "MODEL=qwen3:8b"
set "REPEATS=%~2"
if "%REPEATS%"=="" set "REPEATS=3"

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
echo Running %MODEL%, %REPEATS% repeats. This can take a while. Progress is saved after every step.
".venv\Scripts\python.exe" -m agentshield.cli live --model %MODEL% --repeats %REPEATS%
:end
pause
