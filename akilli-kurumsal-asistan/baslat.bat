@echo off
REM Windows: ilk kurulum + gelistirme modunda baslatma
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate
pip install -r requirements.txt
if not exist .env ( copy .env.example .env & echo .env olusturuldu. Demo icin DEBUG=true yapin, sonra tekrar calistirin. & pause & exit /b )
streamlit run app.py
