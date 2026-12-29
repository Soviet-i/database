param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$EmfPath,
    [string]$SavedModelPath,
    [int]$Flags = 9
)
# 只导出、不预先 Save，用来判断「先保存」是否触发 PD 重排连线。
$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess) { throw 'Run with 32-bit Windows PowerShell.' }
$source = (Get-Item -LiteralPath $ModelPath).FullName
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EmfPath)
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('edu-probe-' + [Guid]::NewGuid() + [IO.Path]::GetExtension($source))
Copy-Item -LiteralPath $source -Destination $scratch
$app = $null; $model = $null; $diagram = $null
try {
    $app = New-Object -ComObject PowerDesigner.Application
    $model = $app.OpenModel($scratch, $Flags)
    if ($null -eq $model) { throw 'open failed' }
    foreach ($collection in @('PhysicalDiagrams', 'LogicalDiagrams', 'ConceptualDiagrams')) {
        try { $candidates = $model.$collection } catch { continue }
        foreach ($candidate in $candidates) { if ($candidate.Code -eq 'GLOBAL') { $diagram = $candidate; break } }
        if ($null -ne $diagram) { break }
    }
    if ($null -eq $diagram) { throw 'no GLOBAL diagram' }
    $diagram.ExportImage($target)
    Write-Output ('exported ' + (Get-Item -LiteralPath $target).Length)
    if ($SavedModelPath) {
        $saved = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($SavedModelPath)
        $model.Save()
        Copy-Item -LiteralPath $scratch -Destination $saved -Force
        Write-Output ('saved copy ' + $saved)
    }
} finally {
    if ($null -ne $model) { try { $model.Close($false) } catch { } }
    foreach ($r in @($diagram, $model, $app)) { if ($null -ne $r -and [Runtime.InteropServices.Marshal]::IsComObject($r)) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($r) } }
    Remove-Item -LiteralPath $scratch -ErrorAction SilentlyContinue
}
