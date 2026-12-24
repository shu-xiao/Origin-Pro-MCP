@echo off
rem Installs uv (if it is missing), downloads or updates Origin Pro MCP, and adds it to ChatGPT desktop and Codex.
setlocal
set "PYTHONUTF8=1"
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WinGet\Links;%USERPROFILE%\.local\bin"
echo Origin Pro MCP setup for ChatGPT desktop and Codex
echo.
where uvx >nul 2>nul
if not errorlevel 1 goto download
echo Installing uv...
winget install --id=astral-sh.uv -e --accept-source-agreements --accept-package-agreements
where uvx >nul 2>nul
if not errorlevel 1 goto download
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
where uvx >nul 2>nul
if errorlevel 1 goto failed
:download
echo Downloading Origin Pro MCP. The first time can take a few minutes...
uvx --refresh --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-cli list >nul
if errorlevel 1 goto failed
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-connect folder
if errorlevel 1 goto failed
uvx --quiet --from https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip origin-pro-connect codex
if errorlevel 1 goto failed
echo.
echo Done. Quit ChatGPT desktop and Codex completely and open it again.
pause
exit /b 0
:failed
echo.
echo Setup did not finish. The message above says why.
pause
exit /b 1
