param([switch]$Published)

$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or
    $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or -not $env:RUNNER_TEMP) {
    throw 'This smoke test runs only on a disposable GitHub-hosted Windows runner.'
}

function Invoke-BoundedProcess([string]$File, [string]$Arguments, [int]$Timeout) {
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -PassThru
    try {
        if (-not $process.WaitForExit($Timeout * 1000)) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            throw "Timed out: $(Split-Path -Leaf $File)"
        }
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) {
            throw "$(Split-Path -Leaf $File) exited with code $($process.ExitCode)."
        }
    } finally {
        $process.Dispose()
    }
}

$name = 'ai-writing-office-desktop.exe'
$install = Join-Path $env:RUNNER_TEMP ('office-nsis-' + [Guid]::NewGuid().ToString('N'))
$appPath = Join-Path $install $name
if (Test-Path -LiteralPath $install) { throw 'Expected a fresh install directory.' }

if ($Published) {
    # Test only the public artifact pinned by Downloads; never resolve latest.
    $pinPath = Join-Path $PSScriptRoot '../web/vercel-office/desktop-release.json'
    $pin = Get-Content -LiteralPath $pinPath -Raw | ConvertFrom-Json
    if ($pin.schema -cne 'office.desktop-release.v1' -or $pin.platform -cne 'windows-x64' -or
        $pin.tag -cnotmatch '^build-[0-9]+-[0-9]+-[a-f0-9]{12}$' -or
        $pin.name -cnotmatch '^installer-[0-9]+-AI-Writing-Office-Desktop_[0-9.]+_x64-setup\.exe$' -or
        $pin.sha256 -cnotmatch '^[a-f0-9]{64}$' -or $pin.size_bytes -lt 100000 -or $pin.size_bytes -gt 150000000) {
        throw 'The published Windows installer pin is invalid.'
    }
    $url = 'https://github.com/hungle2006/AI-powered-writing-office-for-journalism/releases/download/' + $pin.tag + '/' + $pin.name
    if ($pin.download_url -cne $url) { throw 'Installer URL does not match its pin.' }
    $installer = "$install-download.exe"
    & curl.exe --fail --silent --show-error --location --max-redirs 3 --proto '=https' --proto-redir '=https' --max-time 60 --max-filesize $pin.size_bytes --output $installer -- $url
    if ($LASTEXITCODE -ne 0 -or (Get-Item -LiteralPath $installer).Length -ne $pin.size_bytes -or
        (Get-FileHash -LiteralPath $installer).Hash -ine $pin.sha256) {
        throw 'Published installer download did not match the pinned size and SHA-256; no executable was run.'
    }
    Write-Host "Verified published Windows installer $($pin.tag), SHA-256 $($pin.sha256)."
}
else {
    $release = Join-Path $PSScriptRoot 'src-tauri/target/release'
    $installers = @(Get-ChildItem -LiteralPath (Join-Path $release 'bundle/nsis') -File -Filter '*.exe')
    if ($installers.Count -ne 1) { throw 'Expected one built NSIS installer.' }
    $installer = $installers[0].FullName
}

# Tauri patches the PE for NSIS, then restores the raw Cargo binary.
# Compare with the payload from this exact installer, not the raw EXE.
$sevenZip = (Get-Command 7z.exe -ErrorAction SilentlyContinue).Source
if (-not $sevenZip) { $sevenZip = Join-Path $env:ProgramFiles '7-Zip/7z.exe' }
$payload = "$install-payload"
& $sevenZip e -y "-o$payload" $installer -r $name
$payloadExe = Join-Path $payload $name
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $payloadExe -PathType Leaf)) {
    throw 'Could not extract the packaged executable from this NSIS installer.'
}
$expectedHash = (Get-FileHash -LiteralPath $payloadExe).Hash

$app = $null
try {
    # NSIS requires /D to be last and its value to be unquoted.
    Invoke-BoundedProcess $installer "/S /D=$install" 90
    if (-not (Test-Path -LiteralPath $appPath -PathType Leaf)) { throw 'The installer did not create the desktop executable.' }
    if ((Get-FileHash -LiteralPath $appPath).Hash -ne $expectedHash) { throw 'Installed executable differs from its NSIS payload.' }

    # Launch the installed app without pairing, credentials or a model call.
    $app = Start-Process -FilePath $appPath -WorkingDirectory $install -PassThru
    $deadline = [DateTime]::UtcNow.AddSeconds(45)
    $ready = $false
    while ([DateTime]::UtcNow -lt $deadline) {
        $app.Refresh()
        if ($app.HasExited) { throw "Desktop exited before opening a window: $($app.ExitCode)." }
        if ($app.MainWindowHandle -ne 0 -and $app.MainWindowTitle -like 'AI Writing Office*') {
            $webview = Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId = $($app.Id) AND Name = 'msedgewebview2.exe'"
            if ($webview) { $ready = $true; break }
        }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw 'No desktop window with a WebView2 child process appeared.' }
    Write-Host 'Clean directory install and packaged desktop/WebView2 startup verified.'
}
finally {
    if ($app -and -not $app.HasExited) {
        if (-not $app.CloseMainWindow() -or -not $app.WaitForExit(10000)) {
            Stop-Process -Id $app.Id -Force -ErrorAction SilentlyContinue
            if (-not $app.WaitForExit(5000)) { throw 'Desktop did not stop for uninstall.' }
        }
    }
    if (Test-Path -LiteralPath $appPath -PathType Leaf) {
        $uninstallers = @(Get-ChildItem -LiteralPath $install -File -Filter 'uninstall*.exe')
        if ($uninstallers.Count -ne 1) { throw 'Expected one uninstaller in the isolated directory.' }
        Invoke-BoundedProcess $uninstallers[0].FullName '/S' 45
        # NSIS may hand off to a temporary uninstaller process.
        $deadline = [DateTime]::UtcNow.AddSeconds(30)
        while ((Test-Path -LiteralPath $appPath) -and [DateTime]::UtcNow -lt $deadline) {
            Start-Sleep -Milliseconds 500
        }
        if (Test-Path -LiteralPath $appPath) { throw 'Uninstall left the desktop executable in place.' }
        Write-Host 'Uninstall removed the packaged executable.'
    }
}
