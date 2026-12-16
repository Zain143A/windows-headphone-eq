@echo off
setlocal
title Headphone EQ installer
cd /d "%~dp0"

where pythonw >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Get it from https://www.python.org/downloads/windows/
  echo ^(tick "Add python.exe to PATH" during setup^), then run this again.
  pause & exit /b 1
)
if not exist "C:\Program Files\EqualizerAPO\config" (
  echo NOTE: Equalizer APO is not installed yet - the EQ won't change any sound until it is.
  echo Download: https://sourceforge.net/projects/equalizerapo/files/latest/download
  echo.
)

for /f "delims=" %%P in ('where pythonw') do if not defined PYW set "PYW=%%P"
set "APP=%~dp0headphone_eq.pyw"

powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Headphone EQ.lnk'); $s.TargetPath='%PYW%'; $s.Arguments='\"%APP%\"'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo Desktop shortcut created.

choice /c YN /m "Start Headphone EQ (minimized) when Windows starts"
if errorlevel 2 goto run
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Headphone EQ.lnk'); $s.TargetPath='%PYW%'; $s.Arguments='\"%APP%\" --minimized'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Save()"
echo Added to startup.

:run
start "" "%PYW%" "%APP%"
echo Done! Enjoy better sound.
timeout /t 3 >nul
