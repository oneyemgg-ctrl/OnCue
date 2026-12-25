$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$verify = $env:ONCUE_SETUP_VERIFY -eq '1'
function Say([string]$Text) { Write-Output $Text }
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
        [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path + ';' +
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links') + ';' +
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps')
}
function Find-Python {
    $candidates = @()
    foreach ($name in @('py.exe','python.exe')) {
        $cmd = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd -and $cmd.Source -notmatch '\\WindowsApps\\python.exe$') { $candidates += $cmd.Source }
    }
    foreach ($base in @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), $env:ProgramFiles)) {
        if ($base -and (Test-Path -LiteralPath $base)) {
            $candidates += @(Get-ChildItem -LiteralPath $base -Directory -Filter 'Python*' -ErrorAction SilentlyContinue |
                Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'python.exe' } |
                Where-Object { Test-Path -LiteralPath $_ -PathType Leaf })
        }
    }
    foreach ($path in $candidates | Select-Object -Unique) {
        try {
            $code = 'import sys; sys.exit(1) if sys.version_info < (3,10) else print(sys.executable)'
            if ([IO.Path]::GetFileName($path) -ieq 'py.exe') { $result = & $path -3 -c $code 2>$null }
            else { $result = & $path -c $code 2>$null }
            if ($LASTEXITCODE -eq 0 -and $result) {
                $actual = [string]($result | Select-Object -Last 1)
                if (Test-Path -LiteralPath $actual -PathType Leaf) { return $actual }
            }
        } catch {}
    }
    return $null
}
function Find-Cloudflared {
    $candidate = Get-Command 'cloudflared.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($candidate) { return $candidate.Source }
    $process = Get-Process cloudflared -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($process -and $process.Path -and (Test-Path -LiteralPath $process.Path)) { return $process.Path }
    $paths = @((Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\cloudflared.exe'), (Join-Path $env:ProgramFiles 'cloudflared\cloudflared.exe'))
    if (${env:ProgramFiles(x86)}) { $paths += (Join-Path ${env:ProgramFiles(x86)} 'cloudflared\cloudflared.exe') }
    foreach ($path in $paths) { if (Test-Path -LiteralPath $path -PathType Leaf) { return $path } }
    $packages = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
    if (Test-Path -LiteralPath $packages) {
        $file = Get-ChildItem -LiteralPath $packages -Directory -Filter 'Cloudflare.cloudflared_*' -ErrorAction SilentlyContinue |
            ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Filter 'cloudflared.exe' -ErrorAction SilentlyContinue } | Select-Object -First 1
        if ($file) { return $file.FullName }
    }
    return $null
}
function Find-OBS {
    $paths = @((Join-Path $env:ProgramFiles 'obs-studio\bin\64bit\obs64.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\obs-studio\bin\64bit\obs64.exe'))
    if (${env:ProgramFiles(x86)}) { $paths += (Join-Path ${env:ProgramFiles(x86)} 'obs-studio\bin\64bit\obs64.exe') }
    foreach ($path in $paths) { if (Test-Path -LiteralPath $path -PathType Leaf) { return $path } }
    $proc = Get-Process obs64 -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($proc) { return 'running' }
    return $null
}
function Install-Dependency([string]$Id) {
    $winget = Get-Command 'winget.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $winget) { throw 'Windows Package Manager (WinGet) is missing. Install/update Microsoft App Installer and try again.' }
    Say "Installing $Id (Windows may request permission)..."
    & $winget.Source install --id $Id --exact --source winget --accept-source-agreements --accept-package-agreements --disable-interactivity
    if ($LASTEXITCODE -ne 0) { throw "WinGet could not install $Id (exit $LASTEXITCODE). Check the Windows installation message." }
    Refresh-Path
}
function Stop-PreviousOnCue {
    # Upgrade only this product. Never stop an arbitrary listener or OBS.
    $base = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'OnCue'))
    $exePattern = '^' + [regex]::Escape($base) + '\\App-\d+\.\d+(?:\.\d+)?\\OnCue\.exe$'
    $enginePattern = [regex]::Escape($base) + '\\App-\d+\.\d+(?:\.\d+)?\\oncue\.py(?=["\s]|$)'
    $old = @(Get-Process -Name 'OnCue' -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -match $exePattern } catch { $false } })
    $inventory = @()
    try { $inventory = @(Get-CimInstance Win32_Process -ErrorAction Stop) }
    catch { try { $inventory = @(Get-WmiObject Win32_Process -ErrorAction Stop) } catch {} }
    $engines = @($inventory | Where-Object { $_.Name -match '^python(?:w|[0-9.]*)?\.exe$' -and $_.CommandLine -match $enginePattern })
    $engineIds = @($engines | ForEach-Object { [int]$_.ProcessId })
    $relays = @($inventory | Where-Object { $_.Name -ieq 'cloudflared.exe' -and $_.ParentProcessId -in $engineIds -and $_.CommandLine -match 'tunnel\s+--url\s+http://127\.0\.0\.1:' })
    if ($old.Count) {
        Say 'Closing the previous OnCue version for the upgrade (OBS stays running)...'
        try { $signal = [Threading.EventWaitHandle]::OpenExisting('Local\OnCueQuit3'); $signal.Set() | Out-Null; $signal.Dispose(); Start-Sleep -Milliseconds 700 } catch {}
        foreach ($proc in $old) {
            $live = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
            if ($live -and $live.Path -match $exePattern) { Stop-Process -Id $live.Id -Force -ErrorAction Stop }
        }
    }
    # Avoid stopping an unrelated process even if its PID has been reused.
    foreach ($item in @($relays)+@($engines)) {
        $current = Get-Process -Id ([int]$item.ProcessId) -ErrorAction SilentlyContinue
        if ($current -and $current.Path -and $item.ExecutablePath -and $current.Path -eq $item.ExecutablePath) {
            try {
                $created = if ($item.CreationDate -is [datetime]) { $item.CreationDate } else { [Management.ManagementDateTimeConverter]::ToDateTime($item.CreationDate) }
                if ([math]::Abs(($current.StartTime-$created).TotalSeconds) -lt 2) { Stop-Process -Id $current.Id -Force -ErrorAction SilentlyContinue }
            } catch {}
        }
    }
}
function Create-Shortcut([string]$Path,[string]$Target,[string]$Working) {
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($Path)
    $link.TargetPath = $Target
    $link.Arguments = '/d /c ""' + $Target + '""'
    $link.WorkingDirectory = $Working
    $link.Description = 'OnCue - OBS Phone Remote'
    $link.IconLocation = "$Target,0"
    $link.Save()
}
function Run-Tests([string]$Python,[string]$Folder) {
    Say 'Checking the packaged application with simulated OBS and YouTube...'
    $before = $env:ONCUE_MEMORY_ONLY
    $env:ONCUE_MEMORY_ONLY = '1'
    Push-Location $Folder
    $oldErrorMode = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Python -B -S 'tests/test_remote.py' 2>&1 | ForEach-Object { $_.ToString() }
        if ($LASTEXITCODE -ne 0) { throw 'OnCue remote self-test failed.' }
        & $Python -B -S 'tests/network.py' 2>&1 | ForEach-Object { $_.ToString() }
        if ($LASTEXITCODE -ne 0) { throw 'Network regression test failed.' }
        & $Python -B -S 'tests/test_native_broadcast.py' 2>&1 | ForEach-Object { $_.ToString() }
        if ($LASTEXITCODE -ne 0) { throw 'Native broadcast adapter test failed.' }
        & (Join-Path (Get-Location) 'BroadcastBridge.exe') --self-test
        if ($LASTEXITCODE -ne 0) { throw 'Native broadcast bridge selector test failed.' }
        & $Python -B -S 'tests/internet.py' 2>&1 | ForEach-Object { $_.ToString() }
        if ($LASTEXITCODE -ne 0) { throw 'OnCue internet authentication self-test failed.' }
    } finally {
        $ErrorActionPreference = $oldErrorMode
        Pop-Location
        if ($null -eq $before) { Remove-Item Env:ONCUE_MEMORY_ONLY -ErrorAction SilentlyContinue } else { $env:ONCUE_MEMORY_ONLY = $before }
    }
}
function Write-Runtime([string]$stage,[string]$python,[string]$cloud) {
    [IO.File]::WriteAllText((Join-Path $stage 'python-path.txt'),$python,(New-Object Text.UTF8Encoding($false)))
    if ($cloud) { [IO.File]::WriteAllText((Join-Path $stage 'cloudflared-path.txt'),$cloud,(New-Object Text.UTF8Encoding($false))) }
}
$stage = $null
$root = $null
try {
    Say 'Checking the installation package...'
    $sha = [Security.Cryptography.SHA256]::Create()
    $inputStream = [IO.File]::OpenRead($env:ONCUE_SETUP_PAYLOAD)
    try { $actualHash = [BitConverter]::ToString($sha.ComputeHash($inputStream)).Replace('-','') }
    finally { $inputStream.Dispose(); $sha.Dispose() }
    if ($actualHash -ne 'A9A78FE5710FEE40ECD8CE9F2F4EC1389E90EC8E0D39B1ED7EFC24722BE5A06F') { throw 'Installer package checksum mismatch.' }
    Refresh-Path
    Say 'Checking Python...'
    $python = Find-Python
    if (-not $python -and -not $verify) { Install-Dependency 'Python.Python.3.12'; $python = Find-Python }
    if (-not $python) { throw 'Python 3.10 or newer was not found.' }
    Say "Python found: $python"
    if ($verify) {
        # The complete embedded archive is exercised, with no changes to installed apps or settings.
        $root = Split-Path -Parent $env:ONCUE_SETUP_PAYLOAD
    } else {
        if (-not (Find-OBS)) { Install-Dependency 'OBSProject.OBSStudio' }
        Say 'Checking mobile data connection dependency...'
        $cloud = Find-Cloudflared
        if (-not $cloud) {
            try { Install-Dependency 'Cloudflare.cloudflared'; $cloud = Find-Cloudflared }
            catch { Say ('Internet mode warning: ' + $_.Exception.Message) }
        }
        if (-not $cloud) { Say 'Local Wi-Fi remains available. Install cloudflared for mobile data.' }
        $root = Join-Path $env:LOCALAPPDATA 'OnCue'
        New-Item -ItemType Directory -Force -Path $root | Out-Null
    }
    $stage = Join-Path $root ('setup-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage | Out-Null
    Add-Type -AssemblyName 'System.IO.Compression.FileSystem'
    [IO.Compression.ZipFile]::ExtractToDirectory($env:ONCUE_SETUP_PAYLOAD,$stage)
    if (-not (Test-Path -LiteralPath (Join-Path $stage 'oncue.py'))) { throw 'Installation package is incomplete.' }
    Run-Tests $python $stage
    Write-Runtime $stage $python $cloud
    if ($verify) {
        Create-Shortcut (Join-Path $stage 'OnCue.lnk') (Join-Path $stage 'OnCue.exe') $stage
        if (-not (Test-Path -LiteralPath (Join-Path $stage 'OnCue.lnk'))) { throw 'Shortcut validation failed.' }
        $report = Join-Path $stage 'desktop-test.txt'
        $proc = Start-Process -FilePath (Join-Path $stage 'OnCue.exe') -ArgumentList ('--smoke "' + $report + '"') -WindowStyle Hidden -PassThru -Wait
        if (Test-Path $report) { Get-Content $report }
        if ($proc.ExitCode -ne 0) { throw 'Native desktop smoke test failed.' }
        $splash = Join-Path $stage 'splash-preview.png'
        $proc = Start-Process -FilePath (Join-Path $stage 'OnCue.exe') -ArgumentList ('--splash-preview "' + $splash + '"') -WindowStyle Hidden -PassThru -Wait
        if ($proc.ExitCode -ne 0 -or -not (Test-Path $splash) -or (Get-Item $splash).Length -lt 1000) { throw 'Splash rendering test failed.' }
        Say 'PASS: platform splash animation rendered to PNG.'
        Say 'PASS: extraction, native app, OBS mock, Internet pairing and shortcut creation.'
        exit 0
    }

    Stop-PreviousOnCue
    $app = Join-Path $root 'App-3.5'
    if (Test-Path -LiteralPath $app) {
        $prior = Join-Path $root ('previous-3.5-' + [Guid]::NewGuid().ToString('N'))
        Move-Item -LiteralPath $app -Destination $prior
    } else { $prior = $null }
    try { Move-Item -LiteralPath $stage -Destination $app; $stage = $null }
    catch { if ($prior -and -not (Test-Path -LiteralPath $app)) { Move-Item -LiteralPath $prior -Destination $app }; throw }
    Say 'Creating Desktop and Start menu shortcuts...'
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    $startMenu = Join-Path ([Environment]::GetFolderPath('Programs')) 'OnCue'
    New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
    foreach ($folder in @($desktop,$startMenu)) {
        if ($folder -and (Test-Path -LiteralPath $folder)) {
            foreach ($name in @('OnCue - Local.lnk','OnCue - Anywhere.lnk')) {
                $old = Join-Path $folder $name
                if (Test-Path -LiteralPath $old) {
                    $shell = New-Object -ComObject WScript.Shell
                    $lnk = $shell.CreateShortcut($old)
                    if (($lnk.Arguments + $lnk.TargetPath) -match 'OnCue' -and ($lnk.Arguments + $lnk.TargetPath) -match 'Start-(OnCue|Anywhere)\.cmd') { Remove-Item -LiteralPath $old -Force }
                }
            }
            Create-Shortcut (Join-Path $folder 'OnCue.lnk') (Join-Path $app 'OnCue.exe') $app
        }
    }
    Say 'Installation complete. Starting OnCue...'
    Start-Process -FilePath (Join-Path $app 'OnCue.exe') -WorkingDirectory $app -WindowStyle Normal
    Say 'Open OBS, connect from OnCue and scan the QR on your phone.'
    exit 0
} catch {
    Say ('Setup stopped: ' + $_.Exception.Message)
    exit 1
} finally {
    if ($stage -and (Test-Path -LiteralPath $stage)) {
        $resolved = (Get-Item -LiteralPath $stage).FullName
        $parent = (Get-Item -LiteralPath $root).FullName
        if ([IO.Path]::GetDirectoryName($resolved) -eq $parent -and [IO.Path]::GetFileName($resolved) -match '^setup-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}
