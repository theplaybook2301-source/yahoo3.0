@echo off
rem ==========================================================================================
rem  TokyoTrip: tai game ve may va mo Unreal Editor (Windows 10/11).
rem    - Lan dau: tai toan bo game vao thu muc DEST (khoang 250 MB), build C++, nhap du lieu.
rem    - Cac lan sau: cap nhat de len ban moi nhat, build lai phan C++ thay doi, nhap lai du lieu
rem      neu du lieu thay doi, roi mo Unreal Editor.
rem  Chi can bam dup vao file nay. Nho dong Unreal Editor truoc khi chay.
rem  Doi thu muc cai game: sua dong "set DEST=" ben duoi. Ban nam trong thu muc game
rem  (...\tokyo-ue5\CAP_NHAT_VA_CHAY.bat) tu nhan thu muc game tu vi tri cua no.
rem ==========================================================================================
setlocal EnableExtensions

set "DEST=F:\Tokyotrip"
set "REPO=https://github.com/theplaybook2301-source/yahoo3.0.git"
set "BRANCH=ccr-8eb6d3ae-zn77y2"

rem Chay tu ban sao trong TEMP: Git co the ghi de chinh file nay khi cap nhat ma khong lam hong lan chay.
rem (Ca khoi ngoac duoc doc truoc khi chay, nen sau "call", "exit /b" khong doc lai file goc.)
if /i not "%~1"=="--tmp" (
  copy /y "%~f0" "%TEMP%\TokyoTrip_CapNhat.bat" >nul
  call "%TEMP%\TokyoTrip_CapNhat.bat" --tmp "%~f0"
  exit /b
)
set "ORIG=%~2"
rem File nam trong thu muc game (co ..\.git): lay thu muc game tu vi tri file
for %%i in ("%ORIG%") do set "ORIGDIR=%%~dpi"
if exist "%ORIGDIR%..\.git\" for %%i in ("%ORIGDIR%..") do set "DEST=%%~fi"

title TokyoTrip - cap nhat va chay
echo ==========================================================
echo  TokyoTrip: tai / cap nhat game vao %DEST%
echo ==========================================================
echo.

rem ---- 1. Unreal Editor phai dang dong
tasklist /fi "imagename eq UnrealEditor.exe" 2>nul | find /i "UnrealEditor.exe" >nul
if not errorlevel 1 (
  echo [!] Unreal Editor dang mo. Hay luu, dong Unreal Editor roi chay lai file nay.
  goto :fail
)

rem ---- 2. Git
where git >nul 2>nul
if errorlevel 1 if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
where git >nul 2>nul
if errorlevel 1 (
  echo [!] May chua cai Git. Cai bang mot trong hai cach, roi chay lai file nay:
  echo     - Mo Command Prompt, go:  winget install --id Git.Git -e
  echo     - Hoac tai tu https://git-scm.com/download/win va cai voi tuy chon mac dinh.
  goto :fail
)

rem ---- 3. Tai lan dau hoac cap nhat
if exist "%DEST%\.git\" goto :update
if exist "%DEST%\" (
  dir /b /a "%DEST%" 2>nul | findstr "^" >nul && (
    echo [!] Thu muc %DEST% da co file nhung khong phai ban tai bang file nay.
    echo     Doi ten thu muc do, vi du thanh %DEST%_cu, roi chay lai file nay.
    goto :fail
  )
)
echo Tai game lan dau, khoang 250 MB...
git clone --depth 1 --branch %BRANCH% --single-branch %REPO% "%DEST%"
if errorlevel 1 goto :fail_git
goto :after_git

:update
echo Tai ban moi nhat...
git -C "%DEST%" fetch --depth 1 origin %BRANCH%
if errorlevel 1 goto :fail_git
rem Ghi de moi file cua game bang ban moi. File Unreal tu sinh (Content\Tokyo, Saved, Binaries...) duoc giu nguyen.
git -C "%DEST%" reset --hard FETCH_HEAD
if errorlevel 1 goto :fail_git

:after_git
for /f %%v in ('git -C "%DEST%" log -1 --format^=%%h') do set "VER=%%v"
echo Phien ban: %VER%
for /f "delims=" %%m in ('git -C "%DEST%" log -1 --format^=%%s') do echo   %%m

rem ---- 4. Build C++, nhap du lieu neu can, mo Unreal Editor
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%DEST%\tokyo-ue5\Tools\win\cap_nhat.ps1" -Dest "%DEST%"
if errorlevel 1 goto :fail
echo.
echo Xong. Co the dong cua so nay.
pause
exit /b 0

:fail_git
echo.
echo [!] Git bao loi, xem dong loi phia tren. Kiem tra mang Internet roi chay lai file nay.
:fail
echo.
pause
exit /b 1
