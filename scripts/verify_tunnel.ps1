<#
.SYNOPSIS
  Verify local Xray Prism port (all-proxy) and Daily split port (foreign via VPS, CN direct).
  Uses curl.exe with explicit --proxy and Chrome User-Agent to avoid api.ip.sb 403 blocks.
#>
[CmdletBinding()]
param(
    [int]$PrismHttpPort = 10809,
    [int]$DailyHttpPort = 10811,
    [string]$ExpectVpsIp = ''
)

$ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36'

function Invoke-CurlProxy($Url, $ProxyUrl, $TimeoutSec = 20) {
    $args = @('-sS', '-m', [string]$TimeoutSec, '-A', $ua)
    if ($ProxyUrl) { $args += @('--proxy', $ProxyUrl) }
    else { $args += @('--noproxy', '*') }
    $args += $Url
    $out = & curl.exe @args 2>&1
    return ($out -join "`n")
}

function Extract-Ip($Text) {
    $m = [regex]::Match($Text, '\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b')
    if ($m.Success) { return $m.Groups[1].Value }
    return $null
}

Write-Host "=== Listening ports check ===" -ForegroundColor Cyan
foreach ($p in @($PrismHttpPort, $DailyHttpPort)) {
    $l = Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue
    if ($l) { Write-Host "  Port $p : LISTENING (PID $($l[0].OwningProcess))" -ForegroundColor Green }
    else { Write-Host "  Port $p : NOT LISTENING" -ForegroundColor Red }
}

$failures = 0

Write-Host "`n=== Prism dedicated port ($PrismHttpPort) — expect VPS IP for BOTH targets ===" -ForegroundColor Cyan
$ip1 = Extract-Ip (Invoke-CurlProxy 'https://api.ipify.org?format=json' "http://127.0.0.1:$PrismHttpPort")
$ip2 = Extract-Ip (Invoke-CurlProxy 'https://myip.ipip.net' "http://127.0.0.1:$PrismHttpPort")
Write-Host "  api.ipify.org via Prism proxy : $ip1"
Write-Host "  myip.ipip.net via Prism proxy : $ip2 (a CN site must ALSO show VPS IP, not home IP)"
if (-not $ip1) { Write-Host '  [FAIL] Prism port could not fetch external IP through tunnel.' -ForegroundColor Red; $failures++ }
if ($ExpectVpsIp -and $ip1 -ne $ExpectVpsIp) { Write-Host "  [FAIL] Expected VPS IP $ExpectVpsIp but got $ip1" -ForegroundColor Red; $failures++ }
if ($ip2 -and $ip1 -and $ip2 -ne $ip1) { Write-Host "  [WARN] CN target showed $ip2 != $ip1 (CN-direct leak rule present!)" -ForegroundColor Yellow }

Write-Host "`n=== Daily split port ($DailyHttpPort) — foreign via VPS, CN direct ===" -ForegroundColor Cyan
$dForeign = Extract-Ip (Invoke-CurlProxy 'https://api.ipify.org?format=json' "http://127.0.0.1:$DailyHttpPort")
$dHomeRaw = Invoke-CurlProxy 'https://myip.ipip.net' "http://127.0.0.1:$DailyHttpPort"
$dHome = Extract-Ip $dHomeRaw
Write-Host "  Foreign target via daily proxy: $dForeign"
Write-Host "  CN target via daily proxy     : $dHome  ($($dHomeRaw.Trim()))"
if (-not $dForeign) { Write-Host '  [FAIL] Daily port foreign request failed.' -ForegroundColor Red; $failures++ }
if ($ExpectVpsIp -and $dForeign -ne $ExpectVpsIp) { Write-Host "  [FAIL] Daily foreign expected $ExpectVpsIp, got $dForeign" -ForegroundColor Red; $failures++ }
if ($ip1 -and $dHome -eq $ip1) { Write-Host '  [FAIL] CN target also went through VPS on daily port (split routing broken).' -ForegroundColor Red; $failures++ }

$sys = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Write-Host "`nWindows system proxy currently: ProxyEnable=$($sys.ProxyEnable), ProxyServer=$($sys.ProxyServer)" -ForegroundColor DarkGray

if ($failures -gt 0) { Write-Host "VERIFY RESULT: $failures CHECK(S) FAILED" -ForegroundColor Red; exit 1 }
Write-Host 'VERIFY RESULT: ALL CHECKS PASSED' -ForegroundColor Green
