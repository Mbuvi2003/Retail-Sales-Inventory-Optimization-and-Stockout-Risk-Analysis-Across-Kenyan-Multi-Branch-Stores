@echo off
title OUK Retail Capstone Dashboard - Eugene Mbuvi
echo Starting OUK Kenyan Retail & Inventory Analytics Dashboard...
cd /d "%~dp0"
py -m streamlit run app.py
pause

