@echo off
title KLOT LOTIEM TEXT WORKSTATION v3
cd /d "%~dp0"
python klot_app.py
if errorlevel 1 pause
