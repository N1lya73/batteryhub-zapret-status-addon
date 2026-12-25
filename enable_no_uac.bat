@echo off
chcp 65001 > nul
setlocal EnableExtensions EnableDelayedExpansion

set "SELF=%~f0"
set "TARGET_SID=%~1"
if not defined TARGET_SID (
    for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value"`) do set "TARGET_SID=%%S"
)

fltmc >nul 2>&1
if errorlevel 1 (
    echo Requesting administrator privileges to update zapret service permissions...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$q=[char]34; Start-Process -FilePath 'cmd.exe' -ArgumentList ('/c ' + $q + $q + $env:SELF + $q + ' ' + $env:TARGET_SID + $q) -Verb RunAs"
    exit /b 0
)

if not defined TARGET_SID (
    echo [ERROR] Could not determine user SID.
    pause
    exit /b 1
)

sc query "zapret" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Windows service "zapret" is not installed.
    echo Install it first via service.bat -^> Install Service.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$sid = $env:TARGET_SID;" ^
    "$raw = sc.exe sdshow zapret;" ^
    "if ($LASTEXITCODE -ne 0) { Write-Error ('sc sdshow failed: ' + ($raw -join ' ')); exit $LASTEXITCODE };" ^
    "$sddl = (($raw | Where-Object { $_ -and $_.Trim() -ne '' }) -join '').Trim();" ^
    "if (-not $sddl.StartsWith('D:')) { Write-Error ('Unexpected SDDL: ' + $sddl); exit 1 };" ^
    "$ace = '(A;;RPWP;;;' + $sid + ')';" ^
    "if ($sddl.Contains($ace)) { Write-Host ('Permissions RP/WP are already granted for ' + $sid); exit 0 };" ^
    "$sIdx = $sddl.IndexOf('S:(');" ^
    "if ($sIdx -ge 0) { $newSddl = $sddl.Substring(0, $sIdx) + $ace + $sddl.Substring($sIdx) } else { $newSddl = $sddl + $ace };" ^
    "$out = sc.exe sdset zapret $newSddl 2>&1;" ^
    "Write-Host ($out -join [Environment]::NewLine);" ^
    "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"

if errorlevel 1 (
    echo [ERROR] Failed to update SDDL on service "zapret".
    pause
    exit /b 1
)

echo.
echo Success! Current user (%TARGET_SID%) can now start and stop "zapret" service without UAC.
pause
exit /b 0
