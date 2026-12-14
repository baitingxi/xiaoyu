@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t = Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*fish.py*' }; if ($t) { $t | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host ('已停止 ' + $t.Count + ' 只小鱼') } else { Write-Host '现在没有在跑的小鱼' }"
timeout /t 3 >nul
exit /b 0