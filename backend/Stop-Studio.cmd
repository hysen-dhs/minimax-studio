@echo off
cd /d "%~dp0Studio"
env\Scripts\python.exe backend\launch.py stop
if errorlevel 1 pause
