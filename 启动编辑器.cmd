@echo off
chcp 65001 >nul
cd /d "%~dp0"
python scripts\editor.py
if errorlevel 1 pause
