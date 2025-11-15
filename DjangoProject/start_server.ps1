# FinLab 快速启动脚本
# 使用方法: .\start_server.ps1

Write-Host "=" -NoNewline -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host " FinLab - 金融数据分析系统" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan

# 检查虚拟环境
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "错误: 虚拟环境不存在，请先运行安装脚本" -ForegroundColor Red
    exit 1
}

# 激活虚拟环境
Write-Host "`n[1/4] 激活虚拟环境..." -ForegroundColor Yellow
.\.venv\Scripts\Activate.ps1

# 检查 MySQL 服务
Write-Host "[2/4] 检查 MySQL 服务..." -ForegroundColor Yellow
$mysqlService = Get-Service -Name MySQL80 -ErrorAction SilentlyContinue
if ($mysqlService -eq $null) {
    Write-Host "警告: MySQL80 服务未找到" -ForegroundColor Red
} elseif ($mysqlService.Status -ne 'Running') {
    Write-Host "MySQL 服务未运行，尝试启动..." -ForegroundColor Yellow
    try {
        Start-Service MySQL80
        Write-Host "MySQL 服务已启动" -ForegroundColor Green
    } catch {
        Write-Host "错误: 无法启动 MySQL 服务，请手动启动或以管理员身份运行" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "MySQL 服务正在运行" -ForegroundColor Green
}

# 数据库迁移
Write-Host "[3/4] 检查数据库迁移..." -ForegroundColor Yellow
python manage.py migrate --no-input

# 启动服务器
Write-Host "[4/4] 启动 Django 开发服务器..." -ForegroundColor Yellow
Write-Host "`n服务器地址:" -ForegroundColor Cyan
Write-Host "  - API 根:        http://127.0.0.1:8000/api/" -ForegroundColor White
Write-Host "  - 健康检查:      http://127.0.0.1:8000/api/health/" -ForegroundColor White
Write-Host "  - Django Admin:  http://127.0.0.1:8000/admin/" -ForegroundColor White
Write-Host "`n按 Ctrl+C 停止服务器`n" -ForegroundColor Gray

python manage.py runserver 8000
