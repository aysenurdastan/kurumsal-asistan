#!/usr/bin/env bash
# Linux/Mac: ilk kurulum + başlatma
set -e
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
if [ ! -f .env ]; then cp .env.example .env; echo ".env oluşturuldu. Demo için DEBUG=true yapıp tekrar çalıştırın."; exit 0; fi
streamlit run app.py
