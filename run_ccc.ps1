# CCC 猎鲸一键启动 (Windows/Linux 通用：优先 python，其次 python3)
Set-Location "D:\Polymarket_Bot"
$py = $null
foreach ($cmd in @('python', 'python3')) {
    if (Get-Command $cmd -ErrorAction SilentlyContinue) { $py = $cmd; break }
}
if (-not $py) { Write-Host '未找到 python 或 python3，请先安装 Python 并加入 PATH'; pause; exit 1 }
& $py ccc.py
if ($LASTEXITCODE -ne 0) { pause }
