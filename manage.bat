@echo off
rem Thin launcher for the TAXI EMPIRE free local stack.
rem   manage.bat start
rem   manage.bat status
rem   manage.bat stop
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0manage.ps1" %*
