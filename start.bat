@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul && (py grader.py) || (python grader.py)
pause
