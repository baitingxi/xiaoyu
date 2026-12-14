@echo off
chcp 65001 >nul
cd /d "%~dp0"

netstat -ano | findstr ":8977" | findstr "LISTENING" >nul 2>nul
if not errorlevel 1 (
  echo 小鱼已经在跑了，看屏幕右下角。
  timeout /t 3 >nul
  exit /b 0
)

set "PYW="
for %%P in ("D:\python3\pythonw.exe" "%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe" "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe") do (
  if not defined PYW if exist %%P set "PYW=%%~P"
)
if not defined PYW (
  for /f "delims=" %%W in ('where pythonw.exe 2^>nul') do if not defined PYW set "PYW=%%W"
)

if not defined PYW (
  echo 没找到 pythonw.exe，请先安装 Python 3.10 以上并勾选 Add Python to PATH。
  pause
  exit /b 1
)

start "" "%PYW%" "%~dp0fish.py"
exit /b 0