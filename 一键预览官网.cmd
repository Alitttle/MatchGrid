@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title MatchGrid 官网预览
if not exist ".venv311\Scripts\python.exe" (
  echo 当前目录缺少 .venv311 本机环境，请在 FDE 项目目录运行。
  pause
  exit /b 1
)
if not exist "web\dist\index.html" (
  echo 请先在 FDE 项目目录执行 npm.cmd --prefix web run build
  pause
  exit /b 1
)
echo 正在启动 MatchGrid 官网。请保持这个窗口打开，关闭窗口即可结束预览。
echo 本机预约和登录使用独立体验数据，请勿填写真实个人信息。
echo.
".venv311\Scripts\python.exe" -X utf8 -m api.tests.showcase --port 8793 --open-site
if errorlevel 1 (
  echo 启动失败，请检查上方提示。
  pause
  exit /b 1
)
endlocal
