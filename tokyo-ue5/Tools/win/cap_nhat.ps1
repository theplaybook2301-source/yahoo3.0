# TokyoTrip: build C++, nhap du lieu vao Unreal (chi khi du lieu thay doi) va mo Unreal Editor.
# Duoc goi tu CAP_NHAT_VA_CHAY.bat sau khi Git da tai / cap nhat ma nguon. Chay rieng cung duoc:
#   powershell -NoProfile -ExecutionPolicy Bypass -File cap_nhat.ps1 -Dest F:\Tokyotrip
# Chi dung cu phap cua Windows PowerShell 5.1 (co san trong Windows 10/11).
param(
    [string]$Dest = "F:\Tokyotrip",
    [switch]$ForceImport,   # nhap lai du lieu du khong co thay doi
    [switch]$NoLaunch       # chi build (va nhap neu can), khong mo Editor sau cung
)

$ErrorActionPreference = "Continue"   # loi cua git / Build.bat duoc xu ly bang ma thoat ($LASTEXITCODE)

function Say([string]$m) { Write-Host $m }
function Warn([string]$m) { Write-Host $m -ForegroundColor Yellow }
function Fail([string]$m) { Write-Host ""; Write-Host "[!] $m" -ForegroundColor Red; exit 1 }

$Proj = Join-Path $Dest "tokyo-ue5\Unreal\TokyoTrip"
$UProject = Join-Path $Proj "TokyoTrip.uproject"
if (-not (Test-Path -LiteralPath $UProject)) { Fail "Khong thay $UProject. Chay CAP_NHAT_VA_CHAY.bat de tai game truoc." }
$Assoc = [string](Get-Content -LiteralPath $UProject -Raw | ConvertFrom-Json).EngineAssociation   # vi du "5.8"

# ---------------------------------------------------------------- 1. tim Unreal Engine dung phien ban
function Test-Engine([string]$Dir) {
    if (-not $Dir) { return $false }
    $Dir = $Dir.Trim().Trim('"')
    if (-not $Dir) { return $false }
    if (-not (Test-Path -LiteralPath (Join-Path $Dir "Engine\Binaries\Win64\UnrealEditor.exe"))) { return $false }
    $verFile = Join-Path $Dir "Engine\Build\Build.version"
    if (Test-Path -LiteralPath $verFile) {
        try {
            $v = Get-Content -LiteralPath $verFile -Raw | ConvertFrom-Json
            return (("{0}.{1}" -f $v.MajorVersion, $v.MinorVersion) -eq $Assoc)
        } catch { return $true }
    }
    return $true
}

$EngineFile = Join-Path $Dest "engine_path.txt"   # nho duong dan cho lan sau (Git khong dung toi file nay)
$cands = New-Object System.Collections.Generic.List[string]
if (Test-Path -LiteralPath $EngineFile) { $cands.Add([string](Get-Content -LiteralPath $EngineFile -TotalCount 1)) }
foreach ($key in @("HKLM:\SOFTWARE\EpicGames\Unreal Engine\$Assoc", "HKLM:\SOFTWARE\WOW6432Node\EpicGames\Unreal Engine\$Assoc")) {
    try { $cands.Add([string](Get-ItemProperty -Path $key -Name InstalledDirectory -ErrorAction Stop).InstalledDirectory) } catch {}
}
try {
    $builds = Get-ItemProperty -Path "HKCU:\SOFTWARE\Epic Games\Unreal Engine\Builds" -ErrorAction Stop
    foreach ($prop in $builds.PSObject.Properties) { if ($prop.Name -notlike "PS*") { $cands.Add([string]$prop.Value) } }
} catch {}
$launcherDat = if ($env:ProgramData) { Join-Path $env:ProgramData "Epic\UnrealEngineLauncher\LauncherInstalled.dat" } else { "" }
if ($launcherDat -and (Test-Path -LiteralPath $launcherDat)) {
    try {
        foreach ($inst in (Get-Content -LiteralPath $launcherDat -Raw | ConvertFrom-Json).InstallationList) {
            if ($inst.AppName -eq "UE_$Assoc") { $cands.Add([string]$inst.InstallLocation) }
        }
    } catch {}
}
foreach ($drive in [System.IO.DriveInfo]::GetDrives()) {
    if ($drive.DriveType -ne [System.IO.DriveType]::Fixed -or -not $drive.IsReady) { continue }
    foreach ($rel in @("UE\UE_$Assoc", "UE_$Assoc", "Epic Games\UE_$Assoc", "Program Files\Epic Games\UE_$Assoc",
                       "Unreal\UE_$Assoc", "UnrealEngine\UE_$Assoc")) {
        $cands.Add((Join-Path $drive.RootDirectory.FullName $rel))
    }
}
$Engine = $null
foreach ($c in $cands) { if (Test-Engine $c) { $Engine = $c.Trim().Trim('"'); break } }
while (-not $Engine) {
    Warn "Khong tu tim thay Unreal Engine $Assoc."
    $typed = Read-Host "Nhap thu muc cai Unreal Engine $Assoc (vi du F:\UE\UE_$Assoc), hoac Enter de thoat"
    if (-not $typed) { Fail "Chua co duong dan Unreal Engine $Assoc." }
    if (Test-Engine $typed) { $Engine = $typed.Trim().Trim('"') }
    else { Warn "Thu muc nay khong co Engine\Binaries\Win64\UnrealEditor.exe ban $Assoc." }
}
Set-Content -LiteralPath $EngineFile -Value $Engine -Encoding UTF8
$Editor = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"
Say "Unreal Engine: $Engine"

# ---------------------------------------------------------------- 2. build C++ (chi dich lai phan thay doi)
$BuildBat = Join-Path $Engine "Engine\Build\BatchFiles\Build.bat"
Say ""
Say "Build C++ (TokyoTripEditor, Win64, Development). Lan dau co the mat vai phut..."
& $BuildBat TokyoTripEditor Win64 Development "-Project=$UProject" -WaitMutex
if ($LASTEXITCODE -ne 0) {
    Fail ("Build C++ bao loi (ma $LASTEXITCODE). Chup man hinh cac dong co chu 'error' phia tren va gui cho Claude.`n" +
          "    Can Visual Studio 2022 (hoac Build Tools) voi 'Desktop development with C++'.")
}

# ---------------------------------------------------------------- 3. co can nhap lai du lieu khong?
$Head = [string](git -C $Dest rev-parse HEAD)
if ($LASTEXITCODE -ne 0 -or -not $Head) { Fail "Khong doc duoc phien ban Git trong $Dest." }
$Head = $Head.Trim()
$Saved = Join-Path $Proj "Saved"
New-Item -ItemType Directory -Force -Path $Saved | Out-Null
$OkFile = Join-Path $Saved "TokyoImport.ok"
$PendFile = Join-Path $Saved "TokyoImport.pending"
$MapFile = Join-Path $Proj "Content\Shibuya.umap"

function Read-Ok {
    if (-not (Test-Path -LiteralPath $OkFile)) { return "" }
    $line = Get-Content -LiteralPath $OkFile -TotalCount 1
    if ($null -eq $line) { return "" }
    return ([string]$line).Trim()
}

$Need = $true
$Why = "lan dau"
$Last = Read-Ok
if ($ForceImport) {
    $Why = "theo yeu cau (-ForceImport)"
} elseif (-not (Test-Path -LiteralPath $MapFile)) {
    $Why = "chua co level Shibuya"
} elseif ($Last -eq $Head) {
    $Need = $false
} elseif ($Last) {
    git -C $Dest cat-file -e "$Last^{commit}" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $changed = @(git -C $Dest diff --name-only $Last $Head -- "tokyo-ue5/Unreal/TokyoTrip/MapData" `
                     "tokyo-ue5/Unreal/TokyoTrip/Content/MapData" "tokyo-ue5/Unreal/TokyoTrip/Content/Python")
        if ($changed.Count -eq 0) {
            $Need = $false
            Set-Content -LiteralPath $OkFile -Value $Head -Encoding ASCII
        } else {
            $Why = "$($changed.Count) file du lieu thay doi"
        }
    } else {
        $Why = "khong so sanh duoc voi ban da nhap truoc"
    }
}

# ---------------------------------------------------------------- 4. nhap du lieu (trong Unreal) hoac mo Unreal
if ($Need) {
    Say ""
    Say "Nhap du lieu vao Unreal ($Why)."
    Say "Unreal se tu mo va chay tokyo_import.py --reimport. Lan dau mat kha lau (bien dich shader, nhap 36 o ban do)."
    Say "Dung dong Unreal va cua so nay cho toi khi co dong 'Da nhap xong'."
    Set-Content -LiteralPath $PendFile -Value $Head -Encoding ASCII
    $script = (Join-Path $Proj "Content\Python\tokyo_import.py")
    if ($script -match '\s') { $script = "tokyo_import.py" } else { $script = $script -replace '\\', '/' }
    $argLine = "`"$UProject`" -ExecutePythonScript=`"$script --reimport --stamp`""
    $proc = Start-Process -FilePath $Editor -ArgumentList $argLine -PassThru
    $t0 = Get-Date
    $nextNote = 1
    $ok = $false
    while ($true) {
        Start-Sleep -Seconds 3
        if ((Read-Ok) -eq $Head) { $ok = $true; break }
        if ($proc.HasExited) { break }
        $mins = [int]((Get-Date) - $t0).TotalMinutes
        if ($mins -ge $nextNote) { Say ("  ... dang nhap, {0} phut" -f $mins); $nextNote = $mins + 1 }
    }
    if (-not $ok) {
        $log = Join-Path $Saved "Logs\TokyoTrip.log"
        Warn "Unreal da dong truoc khi tokyo_import.py bao xong."
        if (Test-Path -LiteralPath $log) {
            Warn "Cac dong cuoi lien quan trong $log :"
            Get-Content -LiteralPath $log -Tail 400 | Select-String -Pattern "Error|\[TokyoTrip\]" | Select-Object -Last 25 |
                ForEach-Object { Write-Host ("  " + $_.Line) }
        }
        Fail "Nhap du lieu chua xong. Gui cho Claude cac dong tren (hoac file $log)."
    }
    Say ("Da nhap xong sau {0:N0} phut." -f ((Get-Date) - $t0).TotalMinutes)
    # Neu Unreal tu dong lai sau khi chay script thi mo lai de choi
    if ($proc.WaitForExit(30000)) {
        if (-not $NoLaunch) { Start-Process -FilePath $Editor -ArgumentList "`"$UProject`"" | Out-Null }
    }
} else {
    Say ""
    Say "Du lieu khong doi tu lan nhap truoc: khong can nhap lai."
    if (-not $NoLaunch) { Start-Process -FilePath $Editor -ArgumentList "`"$UProject`"" | Out-Null }
}

# ---------------------------------------------------------------- 5. loi tat tren Desktop (chi tao mot lan)
try {
    $desk = [Environment]::GetFolderPath("Desktop")
    $lnk = if ($desk) { Join-Path $desk "TokyoTrip - Cap nhat va choi.lnk" } else { "" }
    if ($lnk -and -not (Test-Path -LiteralPath $lnk)) {
        $shell = New-Object -ComObject WScript.Shell
        $sc = $shell.CreateShortcut($lnk)
        $sc.TargetPath = Join-Path $Dest "tokyo-ue5\CAP_NHAT_VA_CHAY.bat"
        $sc.WorkingDirectory = $Dest
        $sc.IconLocation = "$Editor,0"
        $sc.Description = "Cap nhat TokyoTrip len ban moi nhat roi mo Unreal Editor"
        $sc.Save()
        Say "Da tao loi tat 'TokyoTrip - Cap nhat va choi' tren Desktop. Lan sau chi can bam vao do."
    }
} catch { Warn "Khong tao duoc loi tat tren Desktop: $($_.Exception.Message)" }

# ---------------------------------------------------------------- 6. don ban cu trong .git khi qua lon
try {
    $gitBytes = (Get-ChildItem -LiteralPath (Join-Path $Dest ".git") -Recurse -File -Force -ErrorAction Stop |
                 Measure-Object -Property Length -Sum).Sum
    if ($gitBytes -gt 800MB -and (Read-Ok) -eq $Head) {
        Say "Don cac ban cu trong .git..."
        git -C $Dest reflog expire --expire=now --all
        git -C $Dest gc --prune=now --quiet
    }
} catch {}

Say ""
if ($NoLaunch) { Say "Xong (khong mo Editor vi co -NoLaunch)." }
else { Say "Unreal Editor dang mo. Khi Editor hien level Shibuya, bam Play (Alt+P) de choi." }
exit 0
