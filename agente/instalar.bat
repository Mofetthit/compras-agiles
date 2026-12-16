@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Agente de adjuntos - Compras Agiles MFT ===
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo No encontre Python. Instalalo desde https://www.python.org/downloads/
  echo IMPORTANTE: en el instalador marca "Add python.exe to PATH".
  echo Luego vuelve a ejecutar este archivo.
  pause
  exit /b 1
)
echo Instalando librerias...
python -m pip install --upgrade --quiet requests playwright
if not exist agente.ini (
  copy agente.ini.ejemplo agente.ini >nul
  echo.
  echo Se abrira agente.ini: pega tu llave de GitHub en la linea "token =" y guarda.
  notepad agente.ini
)
echo.
echo Programando la tarea para que corra cada 30 minutos...
schtasks /Create /TN "Compras Agiles - Adjuntos" /TR "\"%~dp0ejecutar.bat\"" /SC MINUTE /MO 30 /F >nul
echo.
echo Probando una primera ejecucion...
python agente_adjuntos.py
echo.
echo Listo. Revisa agente.log si algo falla.
pause
