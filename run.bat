@echo off
rem Katta Tanaffus — Windows uchun ishga tushirish: virtual muhit, kutubxonalar, migratsiya, demo ma'lumot, server
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Virtual muhit yaratilmoqda...
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
.venv\Scripts\python.exe manage.py run
pause
