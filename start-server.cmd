@echo off
setlocal
title Project library
echo Keep this window open while using Project library.
echo When the address appears, click Refresh local in your tab or open the address.
where.exe py.exe >nul 2>&1
if errorlevel 1 (
    python -B "%~dp0manager.py" --no-browser %*
) else (
    py -3 -B "%~dp0manager.py" --no-browser %*
)
if errorlevel 1 (
    echo Could not start Project library. Check the error above.
    pause
    exit /b 1
)
