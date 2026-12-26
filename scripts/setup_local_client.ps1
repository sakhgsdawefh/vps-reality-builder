<#
.SYNOPSIS
  Configure local Windows Xray client (E:\dsh\rea\proxy layout) for BOTH:
    - Prism / fingerprint-browser dedicated ports (all traffic via VPS, no CN-direct leak)
    - Daily general proxy split ports (foreign via VPS, CN domains/IPs direct)
  And create/update desktop one-click system-proxy switches and Xray start/stop shortcuts.

.EXAMPLE
  .\setup_local_client.ps1 -LinkFile .\reality-output\node-link.txt -ExpectVpsIp 1.2.3.4

.NOTES
  - Creates timestamped backups of config.template.json and nodes.json before editing.
  - Idempotent: re-running updates/activates node without duplicating inbound entries.
  - Does NOT enable Windows global system proxy by default (leaves current state unchanged).
#>
[CmdletBinding()]
param(
    [string]$Link,
    [string]$LinkFile,
    [string]$ProxyRoot = 'E:\dsh\rea\proxy',
    [string]$NodeName = '',
    [int]$PrismHttpPort = 10809,
    [int]$PrismSocksPort = 10808,
    [int]$DailyHttpPort = 10811,
    [int]$DailySocksPort = 10810,
    [string]$ExpectVpsIp = '',
    [switch]$AutoStart
)

$ErrorActionPreference = 'Stop'

if (-not $Link -and $LinkFile) { $Link = (Get-Content $LinkFile -Raw -Encoding UTF8).Trim() }
if (-not $Link -or -not $Link.StartsWith('vless://')) { throw 'Provide a valid vless:// link via -Link or -LinkFile.' }
if ($NodeName) {
    $baseLink = ($Link -split '#', 2)[0]
    $Link = $baseLink + '#' + [uri]::EscapeDataString($NodeName)
}
if ($DailyHttpPort -in @($PrismHttpPort, $PrismSocksPort) -or $DailySocksPort -in @($PrismHttpPort, $PrismSocksPort)) {
    throw 'Daily ports and Prism ports must be distinct.'
}

$scriptsDir = Join-Path $ProxyRoot 'scripts'
$configDir  = Join-Path $ProxyRoot 'config'
foreach ($f in @('add-node.ps1','activate.ps1','start.ps1','stop.ps1')) {
    if (-not (Test-Path (Join-Path $scriptsDir $f))) { throw "Missing $scriptsDir\$f. -ProxyRoot must be a compatible Xray workspace." }
}
$tplPath   = Join-Path $configDir 'config.template.json'
$nodesPath = Join-Path $configDir 'nodes.json'
if (-not (Test-Path $tplPath)) { throw "Missing $tplPath" }

$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
Copy-Item $tplPath "$tplPath.bak-$ts" -Force
if (Test-Path $nodesPath) { Copy-Item $nodesPath "$nodesPath.bak-$ts" -Force }
Write-Host "Backups created with suffix .bak-$ts" -ForegroundColor DarkGray

$tpl = Get-Content $tplPath -Raw -Encoding UTF8 | ConvertFrom-Json
$inbounds = @($tpl.inbounds)

# Resolve existing Prism inbound tags by configured port (fallback to standard template tags)
$prismHttpTag  = ($inbounds | Where-Object { [int]$_.port -eq $PrismHttpPort } | Select-Object -First 1).tag
$prismSocksTag = ($inbounds | Where-Object { [int]$_.port -eq $PrismSocksPort } | Select-Object -First 1).tag
if (-not $prismHttpTag)  { $prismHttpTag = 'http-in' }
if (-not $prismSocksTag) { $prismSocksTag = 'socks-in' }

# Remove old script-managed daily inbounds (by tag or port) before re-adding, so re-runs never duplicate ports
$inbounds = @($inbounds | Where-Object { $_.tag -notin @('socks-daily','http-daily') -and [int]$_.port -notin @($DailyHttpPort, $DailySocksPort) })
$inbounds += [pscustomobject]@{
    tag = 'socks-daily'; listen = '127.0.0.1'; port = $DailySocksPort; protocol = 'socks'
    settings = [pscustomobject]@{ auth = 'noauth'; udp = $true }
}
$inbounds += [pscustomobject]@{
    tag = 'http-daily'; listen = '127.0.0.1'; port = $DailyHttpPort; protocol = 'http'
    settings = [pscustomobject]@{ allowTransparent = $false }
}
$tpl.inbounds = $inbounds

$managedTags = @($prismHttpTag, $prismSocksTag, 'http-daily', 'socks-daily')
$keptRules = @()
if ($tpl.routing -and $tpl.routing.rules) {
    $keptRules = @($tpl.routing.rules | Where-Object {
        $rt = @($_.inboundTag)
        -not ($rt.Count -gt 0 -and @($rt | Where-Object { $_ -in $managedTags }).Count -gt 0)
    })
}
$newRules = @(
    [pscustomobject]@{ type = 'field'; inboundTag = @($prismHttpTag, $prismSocksTag); ip = @('geoip:private'); outboundTag = 'block' },
    [pscustomobject]@{ type = 'field'; inboundTag = @('http-daily','socks-daily'); domain = @('geosite:private','geosite:cn'); outboundTag = 'direct' },
    [pscustomobject]@{ type = 'field'; inboundTag = @('http-daily','socks-daily'); ip = @('geoip:private','geoip:cn'); outboundTag = 'direct' }
)
if (-not $tpl.routing) { $tpl | Add-Member -NotePropertyName routing -NotePropertyValue ([pscustomobject]@{}) }
$tpl.routing | Add-Member -NotePropertyName domainStrategy -NotePropertyValue 'IPIfNonMatch' -Force
$tpl.routing.rules = @($newRules + $keptRules)

$utf8NoBom = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($tplPath, ($tpl | ConvertTo-Json -Depth 15), $utf8NoBom)

# Import/activate node and restart xray so new template & node take effect
& (Join-Path $scriptsDir 'add-node.ps1') -Link $Link
& (Join-Path $scriptsDir 'stop.ps1')
& (Join-Path $scriptsDir 'start.ps1')
Start-Sleep -Seconds 2

# Daily system-proxy ON/OFF scripts with WinINet immediate refresh (Chrome/Edge pick up without restart)
$onScript = @'
$ErrorActionPreference = 'Stop'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Set-ItemProperty -Path $key -Name ProxyEnable -Value 1 -Type DWord
Set-ItemProperty -Path $key -Name ProxyServer -Value '127.0.0.1:__DAILY_PORT__' -Type String
Set-ItemProperty -Path $key -Name ProxyOverride -Value 'localhost;127.*;<local>' -Type String
$sig = '[DllImport("wininet.dll", SetLastError=true)] public static extern bool InternetSetOption(System.IntPtr hInternet, int dwOption, System.IntPtr lpBuffer, int dwBufferLength);'
Add-Type -MemberDefinition $sig -Name WinInet -Namespace Native -ErrorAction SilentlyContinue
[Native.WinInet]::InternetSetOption([System.IntPtr]::Zero, 39, [System.IntPtr]::Zero, 0) | Out-Null
[Native.WinInet]::InternetSetOption([System.IntPtr]::Zero, 37, [System.IntPtr]::Zero, 0) | Out-Null
'@ -replace '__DAILY_PORT__', [string]$DailyHttpPort

$offScript = @'
$ErrorActionPreference = 'Stop'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Set-ItemProperty -Path $key -Name ProxyEnable -Value 0 -Type DWord
$sig = '[DllImport("wininet.dll", SetLastError=true)] public static extern bool InternetSetOption(System.IntPtr hInternet, int dwOption, System.IntPtr lpBuffer, int dwBufferLength);'
Add-Type -MemberDefinition $sig -Name WinInet -Namespace Native -ErrorAction SilentlyContinue
[Native.WinInet]::InternetSetOption([System.IntPtr]::Zero, 39, [System.IntPtr]::Zero, 0) | Out-Null
[Native.WinInet]::InternetSetOption([System.IntPtr]::Zero, 37, [System.IntPtr]::Zero, 0) | Out-Null
'@

$onPath  = Join-Path $scriptsDir 'daily-proxy-on.ps1'
$offPath = Join-Path $scriptsDir 'daily-proxy-off.ps1'
[System.IO.File]::WriteAllText($onPath,  $onScript,  $utf8NoBom)
[System.IO.File]::WriteAllText($offPath, $offScript, $utf8NoBom)

$ws = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')

function New-Shortcut($Path, $Target, $ArgsLine, $WorkDir, $Desc) {
    $s = $ws.CreateShortcut($Path)
    $s.TargetPath = $Target
    $s.Arguments = $ArgsLine
    $s.WorkingDirectory = $WorkDir
    $s.Description = $Desc
    $s.Save()
}

New-Shortcut (Join-Path $desktop '开启日常外网（国内外自动分流）.lnk') 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$onPath`"" $ProxyRoot 'Enable daily split system proxy (CN direct, foreign via VPS)'
New-Shortcut (Join-Path $desktop '关闭日常外网（恢复直连）.lnk') 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$offPath`"" $ProxyRoot 'Disable system proxy (restore direct)'
New-Shortcut (Join-Path $desktop '启动 Prism 专用代理.lnk') 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$scriptsDir\start.ps1`"" $ProxyRoot 'Start local Xray for Prism (ports 10809/10808)'
New-Shortcut (Join-Path $desktop '停止 Prism 专用代理.lnk') 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$scriptsDir\stop.ps1`"" $ProxyRoot 'Stop local Xray for Prism'

if ($AutoStart) {
    $startupDir = [Environment]::GetFolderPath('Startup')
    New-Shortcut (Join-Path $startupDir 'Prism-Xray-AutoStart.lnk') 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$scriptsDir\start.ps1`"" $ProxyRoot 'Auto-start local Xray on user logon (does not change system proxy)'
}

Write-Host ""
Write-Host "LOCAL CLIENT SETUP OK" -ForegroundColor Green
Write-Host "  Prism dedicated ports (ALL via VPS) : HTTP 127.0.0.1:$PrismHttpPort / SOCKS5 127.0.0.1:$PrismSocksPort"
Write-Host "  Daily split ports (CN direct)       : HTTP 127.0.0.1:$DailyHttpPort / SOCKS5 127.0.0.1:$DailySocksPort"
Write-Host "  Desktop ON/OFF switches created; Windows system proxy left in its current state."

$verifyScript = Join-Path $PSScriptRoot 'verify_tunnel.ps1'
if (Test-Path $verifyScript) {
    if ($ExpectVpsIp) { & $verifyScript -PrismHttpPort $PrismHttpPort -DailyHttpPort $DailyHttpPort -ExpectVpsIp $ExpectVpsIp }
    else { & $verifyScript -PrismHttpPort $PrismHttpPort -DailyHttpPort $DailyHttpPort }
}
