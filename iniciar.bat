@echo off
rem Abre Servidocumentos. La primera vez instala lo necesario (requiere Python 3.12 o superior).
cd /d "%~dp0"
if not exist .venv (
  echo Instalando Servidocumentos por primera vez, espere unos minutos...
  python -m venv .venv || goto error
  .venv\Scripts\python -m pip install -r requirements.txt || goto error
)
start "" http://localhost:8501
.venv\Scripts\python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
pause
exit /b

:error
echo No se pudo instalar. Revise que Python este instalado y que haya internet.
pause
