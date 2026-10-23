@echo off
chcp 65001 >nul
cd /d "%~dp0"
python scripts\editor.py --mod mods\city_lab\mod.json
if errorlevel 1 pause
