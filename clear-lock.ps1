<#
.SYNOPSIS
Stops dashboard launchers that can lock this repository's virtual environment.

.DESCRIPTION
Run after closing the dashboard normally, or confirm each matching process when
prompted. Only launchers running from this repository's .venv are targeted.
Other processes may also hold the executable open. Stopping a launcher does not
necessarily stop its Python child processes.

.EXAMPLE
.\clear-lock.ps1 -WhatIf

.EXAMPLE
.\clear-lock.ps1
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param()

$dashboardName = 'penroseparquetry-ui'
$executable = [System.IO.Path]::GetFullPath(
    (Join-Path $PSScriptRoot '.venv\Scripts\penroseparquetry-ui.exe')
)
$candidates = @(Get-Process -ErrorAction Stop | Where-Object ProcessName -eq $dashboardName)
$matches = @()

foreach ($candidate in $candidates) {
    if (-not $candidate.Path) {
        Write-Warning "Cannot determine the executable path for PID $($candidate.Id); skipping it."
    } elseif ([string]::Equals($candidate.Path, $executable, [System.StringComparison]::OrdinalIgnoreCase)) {
        $matches += $candidate
    }
}

if ($matches.Count -eq 0) {
    Write-Host 'No dashboard launchers from this virtual environment were found. Another process may hold the file open.'
    return
}

foreach ($process in $matches) {
    if ($PSCmdlet.ShouldProcess("$executable (PID $($process.Id))", 'Stop process')) {
        Stop-Process -Id $process.Id -ErrorAction Stop
        Write-Host "Stop requested for PID $($process.Id). Retry uv run penroseparquetry-ui after it exits."
    }
}