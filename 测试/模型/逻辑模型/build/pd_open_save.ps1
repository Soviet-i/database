param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [switch]$Save
)
$ErrorActionPreference = 'Stop'
if ([Environment]::Is64BitProcess) { throw 'Run this script with 32-bit Windows PowerShell.' }
$source = (Get-Item -LiteralPath $ModelPath).FullName
$app = $null
$model = $null
try {
    $app = New-Object -ComObject PowerDesigner.Application
    $model = $app.OpenModel($source, 9)
    if ($null -eq $model) { throw 'PowerDesigner did not open the model.' }
    Write-Output ('opened ' + $model.Name + ' | ' + $model.ClassName)
    if ($Save) {
        $model.Save()
        Write-Output 'saved'
    }
} catch {
    Write-Output ('ERROR: ' + $_.Exception.Message)
    throw
} finally {
    if ($null -ne $model) { try { $model.Close($false) } catch { } }
    foreach ($reference in @($model, $app)) {
        if ($null -ne $reference -and [Runtime.InteropServices.Marshal]::IsComObject($reference)) {
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($reference)
        }
    }
}
