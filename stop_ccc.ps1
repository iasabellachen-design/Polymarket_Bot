# 终止 CCC 监控程序
Write-Host "正在查找并终止 Python 进程..." -ForegroundColor Yellow

# 查找所有 Python 进程
$pythonProcesses = Get-Process python -ErrorAction SilentlyContinue

if ($pythonProcesses) {
    foreach ($proc in $pythonProcesses) {
        Write-Host "发现进程: PID $($proc.Id) - $($proc.ProcessName)" -ForegroundColor Cyan
        try {
            Stop-Process -Id $proc.Id -Force
            Write-Host "✓ 已终止进程 PID $($proc.Id)" -ForegroundColor Green
        } catch {
            Write-Host "✗ 无法终止进程 PID $($proc.Id): $_" -ForegroundColor Red
        }
    }
} else {
    Write-Host "未找到运行中的 Python 进程" -ForegroundColor Gray
}

Write-Host "`n清理完成！" -ForegroundColor Green
Write-Host "按任意键退出..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
