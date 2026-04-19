@echo off
setlocal enabledelayedexpansion
title Project Management Platform Launcher

set "PROJ_DIR=%~dp0"
set "PROJ_DIR=%PROJ_DIR:~0,-1%"
set "VENV_PYTHON=%PROJ_DIR%\.venv\Scripts\python.exe"

echo ========================================================
echo  Project Management Platform - Full Service Launcher
echo ========================================================

:: --- STEP 1: Stop old processes ---
echo.
echo [1/5] Stopping old processes...
taskkill /F /IM node.exe /T 2>nul
taskkill /F /IM python.exe /T 2>nul
taskkill /F /IM celery.exe /T 2>nul
powershell -Command "Get-Process | Where-Object {$_.MainWindowTitle -match 'FastAPI Celery Worker|FastAPI Celery Beat|FastAPI Backend|Vue Frontend'} | Stop-Process -Force" 2>nul
timeout /t 2 /nobreak >nul
echo      Done.

:: --- STEP 2: Apollo Config Center ---
echo.
echo [2/5] Checking Apollo Config Center...

docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 goto :DOCKER_READY

echo      Docker is not running. Attempting to start Docker Desktop...
set "DOCKER_EXE="
if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" set "DOCKER_EXE=C:\Program Files\Docker\Docker\Docker Desktop.exe"
if "!DOCKER_EXE!" == "" if exist "%LOCALAPPDATA%\Docker\Docker Desktop.exe" set "DOCKER_EXE=%LOCALAPPDATA%\Docker\Docker Desktop.exe"

if "!DOCKER_EXE!" == "" (
    echo      [ERROR] Docker Desktop not found. Please start Docker Desktop manually and re-run.
    pause
    exit /b 1
)

start "" "!DOCKER_EXE!"
echo      Waiting for Docker Desktop to start (up to 3 minutes)...
set "DOCKER_UP=0"
for /L %%d in (1,1,36) do (
    if "!DOCKER_UP!" == "0" (
        timeout /t 5 /nobreak >nul
        docker info >nul 2>&1
        if !ERRORLEVEL! EQU 0 (
            set "DOCKER_UP=1"
            echo      Docker Desktop is ready!
        ) else (
            set /a DWAIT=%%d*5
            echo      Waiting for Docker... !DWAIT!/180s
        )
    )
)
if "!DOCKER_UP!" == "0" (
    echo.
    echo  [ERROR] Docker Desktop did not start within 3 minutes.
    echo  Please start Docker Desktop manually and re-run.
    pause
    exit /b 1
)

:DOCKER_READY

if not exist "%PROJ_DIR%\apollo-init\sql\01-apolloconfigdb.sql" (
    echo      First run: downloading Apollo init SQL files...
    powershell -ExecutionPolicy Bypass -File "%PROJ_DIR%\apollo-init\Download-SQL.ps1"
    if !ERRORLEVEL! NEQ 0 (
        echo      [WARN] SQL download failed. Skipping Apollo.
        goto :SKIP_APOLLO
    )
) else (
    echo      Apollo SQL init files ready.
)

echo      Starting Apollo containers...
docker compose -f "%PROJ_DIR%\docker-compose.apollo.yml" up -d 2>nul
if %ERRORLEVEL% NEQ 0 (
    docker-compose -f "%PROJ_DIR%\docker-compose.apollo.yml" up -d
    if !ERRORLEVEL! NEQ 0 (
        echo      [WARN] Apollo containers failed to start. Falling back to .env config.
        goto :SKIP_APOLLO
    )
)

:: Check the actual config API endpoint - NOT /actuator/health
:: /actuator/health returns 200 before Apollo config API is ready
:: Accept HTTP 2xx OR 4xx as "ready" (4xx = Apollo up, app not configured yet)
:: Only ConnectionError/timeout means Apollo is truly not ready
echo      Waiting for Apollo Config API to be ready (up to 10 min on first run)...
set "APOLLO_READY=0"
for /L %%i in (1,1,100) do (
    if "!APOLLO_READY!" == "0" (
        powershell -Command "$uri='http://127.0.0.1:8080/configs/project-management-platform/default/application';try{$r=Invoke-WebRequest -Uri $uri -UseBasicParsing -TimeoutSec 5;exit 0}catch{try{$sc=[int]$_.Exception.Response.StatusCode;if($sc -ge 400 -and $sc -lt 500){exit 0}}catch{};exit 1}" >nul 2>&1
        if !ERRORLEVEL! EQU 0 (
            set "APOLLO_READY=1"
            echo      Apollo Config API is ready!
        ) else (
            set /a WAITED=%%i*6
            echo      Waiting... !WAITED!/600s (first run needs time to pull Docker images)
            timeout /t 6 /nobreak >nul
        )
    )
)
if "!APOLLO_READY!" == "0" (
    echo.
    echo  =========================================================
    echo  [ERROR] Apollo did not become ready within 10 minutes.
    echo  This usually means Docker images are still downloading.
    echo  Please wait a few minutes and re-run start_all.bat.
    echo  You can check progress in Docker Desktop - Containers.
    echo  =========================================================
    pause
    exit /b 1
)

:SKIP_APOLLO

:: --- STEP 3: Celery Worker ---
echo.
echo [3/5] Starting Celery Worker...
start "FastAPI Celery Worker" /MIN /D "%PROJ_DIR%" cmd /k "%VENV_PYTHON% -m celery -A backend_fastapi.core.celery_app:celery_app worker --loglevel=info --pool=eventlet"

:: --- STEP 4: Celery Beat + FastAPI ---
echo [4/5] Starting Celery Beat and FastAPI Backend...
start "FastAPI Celery Beat" /MIN /D "%PROJ_DIR%" cmd /k "%VENV_PYTHON% -m celery -A backend_fastapi.core.celery_app:celery_app beat --loglevel=info"
start "FastAPI Backend" /MIN /D "%PROJ_DIR%" cmd /k "%VENV_PYTHON% -m uvicorn backend_fastapi.main:app --host 0.0.0.0 --port 5000 --reload --no-use-colors"

:: --- STEP 5: Vue Frontend ---
echo [5/5] Starting Vue Frontend...
start "Vue Frontend" /MIN /D "%PROJ_DIR%" cmd /k "npm run dev"

echo.
echo ========================================================
echo  All services started!
echo  Apollo Portal : http://localhost:8070  (apollo / admin)
echo  FastAPI       : http://localhost:5000
echo  Vue Dev       : http://localhost:5173
echo ========================================================
timeout /t 3 >nul
exit
exit
