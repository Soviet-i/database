param(
    [Parameter(Mandatory=$true)][string]$Source,
    [Parameter(Mandatory=$true)][string]$Destination
)
# 覆盖已存在的模型：以共享写方式打开，避免占用锁与沙箱策略导致的拒绝。
$bytes = [IO.File]::ReadAllBytes($Source)
$stream = [IO.File]::Open($Destination, 'Open', 'Write', 'ReadWrite')
try {
    $stream.SetLength(0)
    $stream.Write($bytes, 0, $bytes.Length)
} finally {
    $stream.Close()
}
Write-Output ("wrote {0} bytes -> {1}" -f $bytes.Length, $Destination)
