param(
    [Parameter(Mandatory=$true)][string]$EmfPath,
    [Parameter(Mandatory=$true)][string]$PngPath,
    [double]$Scale = 1.0
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$source = (Get-Item -LiteralPath $EmfPath).FullName
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($PngPath)
$metafile = New-Object System.Drawing.Imaging.Metafile($source)
try {
    $width = [int][Math]::Round($metafile.Width * $Scale)
    $height = [int][Math]::Round($metafile.Height * $Scale)
    $bitmap = New-Object System.Drawing.Bitmap($width, $height)
    try {
        $bitmap.SetResolution(96, 96)
        $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
        try {
            $graphics.Clear([System.Drawing.Color]::White)
            $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $graphics.DrawImage($metafile, 0, 0, $width, $height)
        } finally { $graphics.Dispose() }
        $bitmap.Save($target, [System.Drawing.Imaging.ImageFormat]::Png)
    } finally { $bitmap.Dispose() }
} finally { $metafile.Dispose() }
Write-Output ('rendered ' + $target + ' ' + $width + 'x' + $height)
