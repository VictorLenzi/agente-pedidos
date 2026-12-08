@echo off
rem Abre a API, o ERP simulado e as telas, cada um em uma janela.
cd /d "%~dp0"
start "API" cmd /k .venv\Scripts\python -m uvicorn app.main:app --reload --port 8010
start "ERP simulado" cmd /k .venv\Scripts\python -m uvicorn erp_simulado.main:app --port 8020
start "Telas" cmd /k npm --prefix telas run dev
echo.
echo Quando a janela Telas mostrar "Ready", abra http://127.0.0.1:3010
pause
