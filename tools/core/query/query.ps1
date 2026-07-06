<#
.SYNOPSIS
    Report telemetry-adjacent service, firewall, and DNS-cache state.
.DESCRIPTION
    Read-only: no service, firewall, or DNS changes are made.
    Standalone runnable: powershell -File tools/core/query/query.ps1 [-Json]
#>
param(
    [switch]$Json
)

$ErrorActionPreference = "SilentlyContinue"

$diagTrack = Get-Service -Name "DiagTrack" |
    Select-Object -Property Name, @{N='Status';E={$_.Status.ToString()}}, @{N='StartType';E={$_.StartType.ToString()}}

$telemetryFirewallRules = Get-NetFirewallRule -DisplayName "*telemetry*" |
    Select-Object -Property DisplayName,
        @{N='Enabled';E={$_.Enabled.ToString()}},
        @{N='Direction';E={$_.Direction.ToString()}},
        @{N='Action';E={$_.Action.ToString()}}

$telemetryDomainPattern = "vortex|telemetry|data\.microsoft\.com|watson"
$dnsCacheHits = Get-DnsClientCache |
    Where-Object { $_.Name -match $telemetryDomainPattern } |
    Select-Object -Property Name, Data, TimeToLive

$result = [ordered]@{
    diagtrack_service      = $diagTrack
    telemetry_firewall_rules = @($telemetryFirewallRules)
    dns_cache_telemetry_hits = @($dnsCacheHits)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 4
} else {
    Write-Host "wtf-privacy: telemetry query (read-only)"
    if ($diagTrack) {
        Write-Host ("  DiagTrack service   : {0} (StartType={1})" -f $diagTrack.Status, $diagTrack.StartType)
    } else {
        Write-Host "  DiagTrack service   : not found"
    }
    Write-Host ("  Telemetry firewall rules found : {0}" -f $result.telemetry_firewall_rules.Count)
    Write-Host ("  DNS cache telemetry hits       : {0}" -f $result.dns_cache_telemetry_hits.Count)
    if ($result.dns_cache_telemetry_hits.Count -gt 0) {
        $result.dns_cache_telemetry_hits | ForEach-Object { Write-Host ("    - {0} -> {1}" -f $_.Name, $_.Data) }
    }
}

exit 0
