
param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$EmfPath
)

$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess) {
    throw 'Run this script with 32-bit Windows PowerShell.'
}

$source = (Get-Item -LiteralPath $ModelPath).FullName
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($EmfPath)
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('edu-er-emf-' + [Guid]::NewGuid() + '.cdm')
Copy-Item -LiteralPath $source -Destination $scratch
$app = $null
$model = $null
$diagram = $null
try {
    $app = New-Object -ComObject PowerDesigner.Application
    $model = $app.OpenModel($scratch, 9)
    if ($null -eq $model) { throw 'PowerDesigner did not open the model copy.' }
    foreach ($candidate in $model.ConceptualDiagrams) {
        if ($candidate.Code -eq 'GLOBAL') {
            $diagram = $candidate
            break
        }
    }
    if ($null -eq $diagram) { throw 'The model has no GLOBAL diagram.' }
    $diagram.ExportImage($target)
    if (-not (Test-Path -LiteralPath $target)) { throw 'ExportImage wrote no file.' }
    Write-Output ('exported ' + $target + ' ' + (Get-Item -LiteralPath $target).Length)
} finally {
    if ($null -ne $model) { $model.Close($false) }
    foreach ($reference in @($diagram, $model, $app)) {
        if ($null -ne $reference -and [Runtime.InteropServices.Marshal]::IsComObject($reference)) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($reference)
        }
    }
    Remove-Item -LiteralPath $scratch -ErrorAction SilentlyContinue
}
