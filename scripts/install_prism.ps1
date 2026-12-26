<#
.SYNOPSIS
  Install (or upgrade with -Force) Prism Browser Community on Windows from official
  GitHub Releases (DFarm6/Prism-Browser-Community) into a chosen folder.

  Uses the Windows x64 portable ZIP so files land in the exact target folder, verifies
  SHA-256 against GitHub asset digest (and SHA256SUMS.txt fallback), creates Desktop
  and Start Menu shortcuts, and verifies bundled kernel presence.

.PARAMETER InstallDir
  Target install directory (default: E:\Program Files (x86)\Prism Browser Community).

.PARAMETER Version
  Specific release tag like v0.4.1. Default: latest GitHub release.

.PARAMETER Proxy
  Explicit HTTP proxy URL (e.g. http://127.0.0.1:10809). If omitted, script tests direct
  first and common local proxy ports automatically to find one that reaches GitHub.

.PARAMETER Force
  Allow overwriting an existing non-empty target directory (stops running Prism Browser
  processes of that folder first; browser profile/vault data in %APPDATA%\prism-browser
  is NOT touched).

.PARAMETER SmokeTest
  After install, launch Prism Browser once (removing inherited ELECTRON_RUN_AS_NODE in
  child scope) and confirm window appears; leaves it running for the user.
#>
[CmdletBinding()]
param(
    [string]$InstallDir = 'E:\Program Files (x86)\Prism Browser Community',
    [string]$Version = '',
    [string]$Proxy = '',
    [switch]$Force,
    [switch]$SmokeTest
)

$ErrorActionPreference = 'Stop'
$repo = 'DFarm6/Prism-Browser-Community'

# ---------- 0. Target safety check BEFORE downloading ----------
$targetHasContent = (Test-Path $InstallDir) -and ((Get-ChildItem -Force $InstallDir -ErrorAction SilentlyContinue | Measure-Object).Count -gt 0)
if ($targetHasContent -and -not $Force) {
    throw "Target directory '$InstallDir' is not empty. Pass -Force to overwrite/upgrade (existing profile data in %APPDATA%\prism-browser is preserved)."
}
if ($Force -and (Test-Path $InstallDir)) {
    Get-Process -Name 'Prism Browser' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$InstallDir*" } | ForEach-Object {
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
}

# ---------- 1. Find a working route to GitHub API ----------
$proxyCandidates = @()
if ($Proxy) { $proxyCandidates += $Proxy }
# Test direct only after explicit proxy, or first if no explicit proxy
if (-not $Proxy) { $proxyCandidates += '' }
$winInet = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' -ErrorAction SilentlyContinue
$winProxy = if ($winInet.ProxyEnable -eq 1 -and $winInet.ProxyServer) { "http://$($winInet.ProxyServer)" } else { '' }
foreach ($p in @('http://127.0.0.1:10809', 'http://127.0.0.1:10811', $winProxy, 'http://127.0.0.1:7890', 'http://127.0.0.1:7892', 'http://127.0.0.1:1080')) {
    if ($p -and $proxyCandidates -notcontains $p) { $proxyCandidates += $p }
}
if ($proxyCandidates -notcontains '') { $proxyCandidates += '' } # final fallback: direct

function Invoke-ReleaseCurl($ArgsList, [string]$Px, [int]$MaxTime = 45) {
    $base = @('-sS', '-L', '--fail', '--connect-timeout', '10', '-m', [string]$MaxTime, '-H', 'User-Agent: vps-reality-builder-installer')
    if ($Px) { $base += @('--proxy', $Px) } else { $base += @('--noproxy', '*') }
    $out = & curl.exe @($base + $ArgsList) 2>&1
    if ($LASTEXITCODE -ne 0) { throw "curl failed (rc=$LASTEXITCODE): $($out -join ' ')" }
    return $out
}

$apiUrl = if ($Version) { "https://api.github.com/repos/$repo/releases/tags/$Version" } else { "https://api.github.com/repos/$repo/releases/latest" }
$workingProxy = $null
$rel = $null
foreach ($px in $proxyCandidates) {
    try {
        $jsonText = (Invoke-ReleaseCurl @($apiUrl) $px 30) -join "`n"
        $parsed = $jsonText | ConvertFrom-Json
        if ($parsed.tag_name -and $parsed.assets) { $rel = $parsed; $workingProxy = $px; break }
    } catch { }
}
if (-not $rel) { throw 'Could not reach GitHub Releases API directly or via local proxies. Specify -Proxy explicitly.' }

$routeLabel = if ($workingProxy) { $workingProxy } else { 'direct (noproxy)' }
Write-Host "Using GitHub route: $routeLabel" -ForegroundColor DarkGray
Write-Host "Release: $($rel.tag_name)"

# ---------- 2. Locate asset & expected SHA-256 ----------
$asset = $rel.assets | Where-Object { $_.name -like 'Prism-Browser-*-windows-x64-portable.zip' } | Select-Object -First 1
if (-not $asset) { throw "No windows-x64-portable.zip asset found in release $($rel.tag_name)." }

$expectedSha = ''
if ($asset.digest -and $asset.digest -like 'sha256:*') { $expectedSha = $asset.digest.Substring(7).Trim().ToLowerInvariant() }
if (-not $expectedSha) {
    $sumsAsset = $rel.assets | Where-Object { $_.name -eq 'SHA256SUMS.txt' } | Select-Object -First 1
    if ($sumsAsset) {
        $sumsText = (Invoke-ReleaseCurl @($sumsAsset.browser_download_url) $workingProxy 30) -join "`n"
        $escName = [regex]::Escape($asset.name)
        $m = [regex]::Match($sumsText, "(?m)^([0-9a-fA-F]{64})\s+$escName\s*$")
        if ($m.Success) { $expectedSha = $m.Groups[1].Value.ToLowerInvariant() }
    }
}
if (-not $expectedSha) { throw 'Could not obtain expected SHA-256 from GitHub digest or SHA256SUMS.txt; refusing unverified install.' }

# ---------- 3. Download & verify SHA-256 ----------
$stage = Join-Path ([System.IO.Path]::GetTempPath()) "prism-deploy-$(Get-Random)"
New-Item -ItemType Directory -Force $stage | Out-Null
$zipPath = Join-Path $stage $asset.name
Write-Host "Downloading $($asset.name) ($([math]::Round($asset.size/1MB,1)) MB) ..." -ForegroundColor Cyan
$null = Invoke-ReleaseCurl @('-o', $zipPath, $asset.browser_download_url) $workingProxy 600

$actualSha = (Get-FileHash $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualSha -ne $expectedSha) {
    Remove-Item $zipPath -Force -ErrorAction SilentlyContinue
    throw "SHA-256 mismatch! Expected $expectedSha, got $actualSha. Downloaded file deleted; nothing installed."
}
Write-Host "SHA-256 verified OK: $actualSha" -ForegroundColor Green

# ---------- 4. Extract to exact target folder ----------
New-Item -ItemType Directory -Force $InstallDir | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $InstallDir)
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue

$exe = Join-Path $InstallDir 'Prism Browser.exe'
if (-not (Test-Path $exe)) { throw "Extraction finished but main executable not found: $exe" }
$kernelExe = Join-Path $InstallDir 'resources\kernels\current\chrome.exe'
$sigStatus = (Get-AuthenticodeSignature $exe).Status

# ---------- 5. Shortcuts ----------
$ws = New-Object -ComObject WScript.Shell
$desktopLnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Prism Browser Community.lnk'
$startLnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'Prism Browser Community.lnk'
foreach ($lnkPath in @($desktopLnk, $startLnk)) {
    $s = $ws.CreateShortcut($lnkPath)
    $s.TargetPath = $exe
    $s.WorkingDirectory = $InstallDir
    $s.IconLocation = "$exe,0"
    $s.Description = 'Prism Browser Community'
    $s.Save()
}

Write-Host ""
Write-Host "PRISM INSTALL OK" -ForegroundColor Green
Write-Host "  Install dir   : $InstallDir"
Write-Host "  Main exe      : $exe (Authenticode: $sigStatus — Community builds are unsigned; zip extraction carries no MOTW)"
Write-Host "  Bundled kernel: $(if (Test-Path $kernelExe) { $kernelExe + ' (present)' } else { 'NOT FOUND - check resources\kernels' })"
Write-Host "  Shortcuts     : Desktop & Start Menu -> Prism Browser Community"
Write-Host "  Profile data  : %APPDATA%\prism-browser\vault (created on first run; NOT inside install dir)"

if ($SmokeTest) {
    # Critical: DSH agent shells inherit ELECTRON_RUN_AS_NODE=1 which makes Electron exit silently as Node.
    Remove-Item Env:\ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
    $p = Start-Process -FilePath $exe -WorkingDirectory $InstallDir -PassThru
    Start-Sleep -Seconds 12
    $running = Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $exe }
    $wins = Get-Process -Name 'Prism Browser' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 }
    Write-Host "  Smoke test    : $($running.Count) Prism processes running; main window handle present: $([bool]($wins))" -ForegroundColor Green
}
