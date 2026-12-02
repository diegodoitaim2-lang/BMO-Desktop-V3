@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" set "PATH=%CD%\.venv\Scripts;%PATH%"
if not defined BMO_ELECTRON_OUTPUT_DIR set "BMO_ELECTRON_OUTPUT_DIR=%CD%\electron-release"
if not defined BMO_PYI_WORK_DIR set "BMO_PYI_WORK_DIR=%CD%\build\pyinstaller"

title [BMO] Build para VM

echo ============================================
echo  BMO — Build Seguro para VM
echo ============================================
echo.

REM ==============================================
REM 1. Verificar pré-requisitos
REM ==============================================
echo [1/6] Verificando pre-requisitos...

where python >nul 2>&1
if errorlevel 1 (
    echo ERRO: Python nao encontrado
    exit /b 1
)

where node >nul 2>&1
if errorlevel 1 (
    echo ERRO: Node.js nao encontrado
    exit /b 1
)

python tools\check_windows_assets.py
if errorlevel 1 exit /b 1

set "missing="
for %%T in (tsc vite electron-builder) do (
    if not exist "node_modules\.bin\%%T.cmd" (
        echo PENDENTE: %%T - conferir package-lock.json
        set "missing=1"
    )
)
python -m PyInstaller --version
if errorlevel 1 (
    echo PENDENTE: PyInstaller - conferir requirements-backend.txt
    set "missing=1"
)
if defined missing exit /b 1
REM Dependencies were installed by the CI setup step; validate the installed
REM environment without requiring a populated local package cache.
python -m pip check
if errorlevel 1 exit /b 1

echo OK
echo.

REM ==============================================
REM 2. Build do frontend React
REM ==============================================
echo [2/6] Compilando frontend React...
call npm run build
if errorlevel 1 (
    echo ERRO: Frontend nao compilou
    exit /b 1
)
echo OK — dist/ pronto
echo.

REM ==============================================
REM 3. Build do backend Python com PyInstaller
REM ==============================================
echo [3/6] Compilando backend Python...

REM Limpar builds anteriores
if exist "backend-dist\bmo_backend" rmdir /s /q "backend-dist\bmo_backend"
if exist "build\pyinstaller" rmdir /s /q "build\pyinstaller"

REM Garantir que os modulos novos sejam incluidos
set BMO_PYI_OPTS=--noconfirm --clean
REM Electron hides the console and requires stdout to receive the API token.
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --onedir --console
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --name bmo_backend
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --distpath backend-dist
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --workpath "%BMO_PYI_WORK_DIR%"
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --specpath "%BMO_PYI_WORK_DIR%"
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-data nanobot
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-submodules nanobot
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all sounddevice
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all yaml --collect-all oauth_cli_kit
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all numpy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all psutil
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all openwakeword
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all scipy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all sklearn
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all tiktoken
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all pydantic
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all loguru
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all httpx
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-all json_repair
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot.cli.commands
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot_integration
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import nanobot_runtime
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.nanobot_runtime
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.migration_backup
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.bmo_features
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.desktop_channels
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import backend.clawhub_adapter
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import chat_websocket
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --collect-submodules websockets
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --paths .
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --paths backend
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import rate_limit
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import sounddevice
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import numpy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import psutil
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import openwakeword
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import scipy
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import sklearn
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import tiktoken
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import loguru
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import pydantic_settings
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import httpx
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import json_repair
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import filelock
set BMO_PYI_OPTS=!BMO_PYI_OPTS! --hidden-import jinja2


echo Executando PyInstaller...
python -m PyInstaller !BMO_PYI_OPTS! backend\bmo_backend.py
if errorlevel 1 (
    echo ERRO: PyInstaller falhou
    exit /b 1
)

REM Verificar se o executavel foi criado
if not exist "backend-dist\bmo_backend\bmo_backend.exe" (
    echo ERRO: bmo_backend.exe nao foi gerado
    exit /b 1
)

echo OK — backend-dist/bmo_backend/bmo_backend.exe
echo.

REM ==============================================
REM 4. Copiar modulos adicionais para o bundle
REM ==============================================
echo [4/6] Copiando modulos adicionais...

if not exist "backend-dist\bmo_backend\nanobot_runtime.py" (
    copy "backend\nanobot_runtime.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: nanobot_runtime.py
)
if not exist "backend-dist\bmo_backend\nanobot_integration.py" (
    copy "backend\nanobot_integration.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: nanobot_integration.py
)
if not exist "backend-dist\bmo_backend\tools.py" (
    copy "backend\tools.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: tools.py
)
if not exist "backend-dist\bmo_backend\rate_limit.py" (
    copy "backend\rate_limit.py" "backend-dist\bmo_backend\" >nul
    if errorlevel 1 exit /b 1
    echo Copiado: rate_limit.py
)

echo OK
echo.

REM ==============================================
REM 5. Build do instalador Electron
REM ==============================================
echo [5/6] Compilando instalador Electron...
set CSC_IDENTITY_AUTO_DISCOVERY=false
echo PyInstaller work dir: %BMO_PYI_WORK_DIR%
echo Electron output dir: %BMO_ELECTRON_OUTPUT_DIR%

REM Remove only generated setup artifacts so an old installer cannot pass validation.
if exist "%BMO_ELECTRON_OUTPUT_DIR%\BMO-v*-x64-setup.exe" del /q "%BMO_ELECTRON_OUTPUT_DIR%\BMO-v*-x64-setup.exe"
if exist "%BMO_ELECTRON_OUTPUT_DIR%\BMO-v*-x64-setup.exe" (
    echo ERRO: Nao foi possivel remover instalador anterior.
    exit /b 1
)
call node_modules\.bin\electron-builder.cmd --win nsis --x64 --publish never --config.directories.output="%BMO_ELECTRON_OUTPUT_DIR%"
if errorlevel 1 (
    echo ERRO: electron-builder falhou
    exit /b 1
)
node tools\test-renderer-smoke.cjs "%BMO_ELECTRON_OUTPUT_DIR%\win-unpacked\BMO.exe"
if errorlevel 1 (
    echo ERRO: O teste visual do renderer empacotado falhou
    exit /b 1
)
echo OK
echo.

REM ==============================================
REM 6. Verificar resultado final
REM ==============================================
echo [6/6] Verificando resultado final...

python tools\check_windows_build.py --electron-output "%BMO_ELECTRON_OUTPUT_DIR%"
if errorlevel 1 (
    echo ERRO: Validacao dos artefatos falhou.
    exit /b 1
)
echo Build gerado, renderer empacotado verificado e estrutura validada. Audio ainda exige teste nativo.
echo Consulte test-results\recovery\windows-build.json e CONTINUAR_NO_WINDOWS.md.
endlocal
exit /b 0
