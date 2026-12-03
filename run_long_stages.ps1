[CmdletBinding()]
param([switch]$DryRun, [string]$Reference = '..\auditable-learning-path-reference')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
# Keep the PC from sleeping while this script runs (released automatically when the process exits).
if (-not $DryRun) {
    Add-Type -Namespace Win32 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
    [void][Win32.Power]::SetThreadExecutionState([uint32]'0x80000001')  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
}
$stages = @('S8', '9+S11+S2+S3', '11+S9+S4', '12', '10+S1', 'S10', 'noise-pairing')
$python = (Get-Command python -ErrorAction Stop).Source
$logRoot = Join-Path $PSScriptRoot 'reproduction_all/logs'
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $logRoot | Out-Null }
$failed = @()
foreach ($stage in $stages) {
    $arguments = @('-B', 'reproduce_all.py', '--stage', $stage, '--workers', '5', '--full', '--reference', $Reference, '-o', 'REPRODUCTION_REPORT.md')
    if ($DryRun) { Write-Output ($python + ' ' + ($arguments -join ' ')); continue }
    $log = Join-Path $logRoot ($stage + '.log')
    try {
        & $python @arguments *> $log
        if ($LASTEXITCODE -ne 0) { $failed += $stage }
    } catch { $_ | Out-File -Append -FilePath $log; $failed += $stage }
}
if ($DryRun) { Write-Output ('python -B reproduce_all.py --reports-only --reference ' + $Reference + ' -o REPRODUCTION_REPORT.md'); exit 0 }
& $python -B reproduce_all.py --reports-only --reference $Reference -o REPRODUCTION_REPORT.md *> (Join-Path $logRoot 'matrix.log')
if ($LASTEXITCODE -ne 0) { $failed += 'matrix' }
Write-Output ('Failed stages: ' + ($failed -join ', '))
if ($failed.Count -gt 0) { exit 1 }
