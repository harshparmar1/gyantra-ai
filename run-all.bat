@echo off
echo Starting Gyantra Full Stack...
start "Gyantra Backend" cmd /k "D:\Gyantra\start-backend.bat"
start "Gyantra Frontend" cmd /k "D:\Gyantra\start-frontend.bat"
echo Gyantra is running!
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://localhost:3000

