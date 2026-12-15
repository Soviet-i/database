param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$EmfPath,
    [string]$DiagramCode = 'GLOBAL',
    [string]$SavedModelPath,
    [int]$Flags = 9
)
$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess) { throw 'Run this script with 32-bit Windows PowerShell.' }
$source = (Get-Item -LiteralPath $ModelPath).FullName
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EmfPath)
$extension = [IO.Path]::GetExtension($source)
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('edu-model-' + [Guid]::NewGuid() + $extension)
Copy-Item -LiteralPath $source -Destination $scratch
$app = $null
$model = $null
$diagram = $null
try {
    $app = New-Object -ComObject PowerDesigner.Application
    $model = $app.OpenModel($scratch, $Flags)
    if ($null -eq $model) { throw 'PowerDesigner did not open the model copy.' }
    $model.Save()
    $candidates = @()
    foreach ($collection in @('PhysicalDiagrams', 'LogicalDiagrams', 'ConceptualDiagrams')) {
        try { $candidates += $model.$collection } catch { }
    }
    foreach ($candidate in $candidates) {
        if ($null -ne $candidate -and $candidate.Code -eq $DiagramCode) {
            $diagram = $candidate
            break
        }
    }
    if ($null -eq $diagram) { throw 'The model has no diagram named ' + $DiagramCode }
    $diagram.ExportImage($target)
    if (-not (Test-Path -LiteralPath $target)) { throw 'ExportImage wrote no file.' }
    Write-Output ('exported ' + $target + ' ' + (Get-Item -LiteralPath $target).Length)
    if ($SavedModelPath) {
        $saved = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($SavedModelPath)
        if (Test-Path -LiteralPath $saved) { Remove-Item -LiteralPath $saved -Force }
        $model.Save()
        Copy-Item -LiteralPath $scratch -Destination $saved -Force
        Write-Output ('saved layout copy ' + $saved)
    }
} finally {
    if ($null -ne $model) { try { $model.Close($false) } catch { } }
    foreach ($reference in @($diagram, $model, $app)) {
        if ($null -ne $reference -and [Runtime.InteropServices.Marshal]::IsComObject($reference)) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($reference)
        }
    }
    Remove-Item -LiteralPath $scratch -ErrorAction SilentlyContinue
}
