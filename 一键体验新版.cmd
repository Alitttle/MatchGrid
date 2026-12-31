@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title MatchGrid 本机体验
if not exist ".venv311\Scripts\python.exe" (
  echo 未找到项目的 .venv311 环境。请在 FDE 项目目录运行本文件。
  pause
  exit /b 1
)
if not exist "web\dist\index.html" (
  echo 未找到前端构建。请在项目目录执行 npm.cmd --prefix web run build
  pause
  exit /b 1
)
echo 正在创建独立的本机体验环境，请保持此窗口打开。
echo 使用虚构的岗位和简历。每次启动都是全新的体验，不会覆盖项目业务库。
echo.
".venv311\Scripts\python.exe" -X utf8 -m api.tests.showcase --port 8792 --open
if errorlevel 1 (
  echo 本次启动已停止，请查看上方提示。
  pause
  exit /b 1
)
endlocal
