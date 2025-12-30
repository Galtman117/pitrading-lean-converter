@echo off
REM ============================================================================
REM Pi Trading to LEAN Converter - Windows Batch Runner
REM ============================================================================
REM
REM This script provides a menu-driven interface for converting Pi Trading
REM data to LEAN format. Customize the paths below for your system.
REM
REM ============================================================================

setlocal enabledelayedexpansion

REM ----------------------------------------------------------------------------
REM CONFIGURATION - Edit these paths for your system
REM ----------------------------------------------------------------------------

set "PITRADING_STOCKS=C:\Users\YourUsername\pitrading\Stocks 022825"
set "PITRADING_MARKET=C:\Users\YourUsername\pitrading\Market 022825"
set "LEAN_OUTPUT=C:\Users\YourUsername\Lean\Data\equity\usa\minute"
set "SCRIPT_DIR=%~dp0"

REM ----------------------------------------------------------------------------

cd /d "%SCRIPT_DIR%"

:MAIN_MENU
cls
echo ========================================================================
echo              PI TRADING TO LEAN DATA CONVERTER
echo ========================================================================
echo.
echo  Source (Stocks): %PITRADING_STOCKS%
echo  Source (Market): %PITRADING_MARKET%
echo  Output:          %LEAN_OUTPUT%
echo.
echo ========================================================================
echo.
echo  CONVERSION OPTIONS:
echo.
echo    1. Convert single symbol (test)
echo    2. Convert multiple symbols
echo    3. Convert all stocks
echo    4. Convert all market data
echo.
echo  VALIDATION:
echo.
echo    5. Validate converted data
echo    6. Validate specific symbols
echo.
echo  OTHER:
echo.
echo    7. View conversion statistics
echo    8. Exit
echo.
echo ========================================================================
echo.
set /p choice="Enter choice (1-8): "

if "%choice%"=="1" goto SINGLE_SYMBOL
if "%choice%"=="2" goto MULTIPLE_SYMBOLS
if "%choice%"=="3" goto ALL_STOCKS
if "%choice%"=="4" goto ALL_MARKET
if "%choice%"=="5" goto VALIDATE_ALL
if "%choice%"=="6" goto VALIDATE_SPECIFIC
if "%choice%"=="7" goto VIEW_STATS
if "%choice%"=="8" goto END

echo Invalid choice. Press any key to try again...
pause >nul
goto MAIN_MENU

:SINGLE_SYMBOL
cls
echo ========================================================================
echo  CONVERT SINGLE SYMBOL
echo ========================================================================
echo.
set /p symbol="Enter symbol (e.g., AAPL, GOOGL, MSFT): "
echo.
echo Converting %symbol%...
echo.
python pitrading_to_lean_converter.py --source "%PITRADING_STOCKS%" --dest "%LEAN_OUTPUT%" %symbol%
echo.
echo Press any key to return to menu...
pause >nul
goto MAIN_MENU

:MULTIPLE_SYMBOLS
cls
echo ========================================================================
echo  CONVERT MULTIPLE SYMBOLS
echo ========================================================================
echo.
echo Enter symbols separated by spaces (e.g., AAPL GOOGL MSFT AMZN)
echo.
set /p symbols="Symbols: "
echo.
echo Converting: %symbols%
echo.
python pitrading_to_lean_converter.py --source "%PITRADING_STOCKS%" --dest "%LEAN_OUTPUT%" %symbols%
echo.
echo Press any key to return to menu...
pause >nul
goto MAIN_MENU

:ALL_STOCKS
cls
echo ========================================================================
echo  CONVERT ALL STOCK DATA
echo ========================================================================
echo.
echo WARNING: This will convert all symbols and may take several hours!
echo.
echo Source: %PITRADING_STOCKS%
echo Output: %LEAN_OUTPUT%
echo.
set /p confirm="Are you sure you want to continue? (Y/N): "
if /i not "%confirm%"=="Y" goto MAIN_MENU
echo.
echo Starting full conversion...
echo.
python pitrading_to_lean_converter.py --source "%PITRADING_STOCKS%" --dest "%LEAN_OUTPUT%"
echo.
echo ========================================================================
echo  CONVERSION COMPLETE
echo ========================================================================
echo.
echo Check conversion_log.txt for details
echo Check conversion_stats.json for statistics
echo.
pause
goto MAIN_MENU

:ALL_MARKET
cls
echo ========================================================================
echo  CONVERT ALL MARKET DATA
echo ========================================================================
echo.
echo WARNING: This will convert all market data and may take several hours!
echo.
echo Source: %PITRADING_MARKET%
echo Output: %LEAN_OUTPUT%
echo.
set /p confirm="Are you sure you want to continue? (Y/N): "
if /i not "%confirm%"=="Y" goto MAIN_MENU
echo.
echo Starting market data conversion...
echo.
python pitrading_to_lean_converter.py --source "%PITRADING_MARKET%" --dest "%LEAN_OUTPUT%"
echo.
echo ========================================================================
echo  CONVERSION COMPLETE
echo ========================================================================
echo.
pause
goto MAIN_MENU

:VALIDATE_ALL
cls
echo ========================================================================
echo  VALIDATE CONVERTED DATA
echo ========================================================================
echo.
echo Validating random sample of converted data...
echo.
python validate_lean_format.py --root "%LEAN_OUTPUT%" --num-symbols 10 --files 5
echo.
pause
goto MAIN_MENU

:VALIDATE_SPECIFIC
cls
echo ========================================================================
echo  VALIDATE SPECIFIC SYMBOLS
echo ========================================================================
echo.
set /p symbols="Enter symbols to validate (e.g., AAPL GOOGL MSFT): "
echo.
python validate_lean_format.py --root "%LEAN_OUTPUT%" --symbols %symbols% --files 10
echo.
pause
goto MAIN_MENU

:VIEW_STATS
cls
echo ========================================================================
echo  CONVERSION STATISTICS
echo ========================================================================
echo.
if exist conversion_stats.json (
    type conversion_stats.json
) else (
    echo No conversion statistics found.
    echo Run a conversion first to generate statistics.
)
echo.
pause
goto MAIN_MENU

:END
echo.
echo Goodbye!
exit /b 0
