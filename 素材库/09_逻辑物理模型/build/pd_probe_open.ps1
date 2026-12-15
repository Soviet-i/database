param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$SavedModelPath,
    [int]$Flags = -1
)
$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess) { throw 'Run with 32-bit Windows PowerShell.' }
$source = (Get-Item -LiteralPath $ModelPath).FullName
$saved = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($SavedModelPath)
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('probe-' + [Guid]::NewGuid() + [IO.Path]::GetExtension($source))
Copy-Item -LiteralPath $source -Destination $scratch
$app = $null; $model = $null
try {
    $app = New-Object -ComObject PowerDesigner.Application
    if ($Flags -ge 0) { $model = $app.OpenModel($scratch, $Flags) } else { $model = $app.OpenModel($scratch) }
    if ($null -eq $model) { throw 'open failed' }
    $model.Save()
    Copy-Item -LiteralPath $scratch -Destination $saved -Force
    Write-Output "saved $saved (flags=$Flags)"
} finally {
    if ($null -ne $model) { try { $model.Close($false) } catch { } }
    foreach ($r in @($model, $app)) { if ($null -ne $r -and [Runtime.InteropServices.Marshal]::IsComObject($r)) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($r) } }
    Remove-Item -LiteralPath $scratch -ErrorAction SilentlyContinue
}
