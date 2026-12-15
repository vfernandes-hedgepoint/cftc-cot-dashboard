@echo off
setlocal

cd /d "C:\Users\vfernandes\Documents\Projects\cftc-cot-dashboard"
start "" "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m streamlit run "C:\Users\vfernandes\Documents\Projects\cftc-cot-dashboard\CoT_streamlit.py" --server.port 8502 --server.headless true --browser.gatherUsageStats false

timeout /t 4 /nobreak >nul
start "" "http://localhost:8502"
