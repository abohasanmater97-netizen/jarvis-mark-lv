@echo off
setlocal
cd /d "%~dp0"
if not exist node_modules\vite\bin\vite.js (
  call npm.cmd ci
  if errorlevel 1 goto failed
)
if not exist dist\sw.js (
  call npm.cmd run build
  if errorlevel 1 goto failed
)
node -e "fetch('http://localhost:4173/manifest.json',{signal:AbortSignal.timeout(2000)}).then(r=>r.json()).then(m=>process.exit(m.short_name==='Forma'?0:1)).catch(()=>process.exit(1))"
if not errorlevel 1 (
  start "" "http://localhost:4173/"
  exit /b
)
call npm.cmd run preview -- --open
if not errorlevel 1 exit /b
:failed
echo Could not launch Forma. Check the output above.
pause
exit /b 1
