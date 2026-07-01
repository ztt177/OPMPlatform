@echo off
chcp 65001 >nul
REM deploy_with_backup.bat - Windows版带备份的快速部署脚本
REM 用法: deploy_with_backup.bat

echo ==========================================
echo   快速部署到远程服务器 (Windows版含备份)
echo ==========================================
echo.

REM 配置
set REMOTE_USER=root
set REMOTE_HOST=8.146.228.47
set REMOTE_PATH=/project/wordToWord
set BACKUP_DIR=/project/backups
for /f "tokens=1-4 delims=/ " %%a in ('date /t') do set TIMESTAMP=%%a%%b%%c
for /f "tokens=1-2 delims=: " %%a in ('time /t') do set TIMESTAMP=%TIMESTAMP%_%%a%%b

REM SSH选项
set SSH_OPTS=-o LogLevel=ERROR -o StrictHostKeyChecking=no

REM 检查是否有文件需要提交
git status --porcelain | findstr "." >nul
if not errorlevel 1 (
    echo [INFO] 检测到未提交的更改，正在提交...
    git add -A
    git commit -m "Auto deploy: %TIMESTAMP%"
    echo [OK] 提交完成
    echo.
)

REM 推送到远程仓库
echo [INFO] 推送到 Git 仓库...
git push origin q/dev
if errorlevel 1 (
    echo [ERROR] Git 推送失败
    exit /b 1
)
echo [OK] Git 推送成功
echo.

REM 获取Git变更的文件列表
echo [INFO] 检测变更文件...
for /f "tokens=*" %%i in ('git diff-tree --no-commit-id --name-only -r HEAD~3..HEAD 2^|nul') do set CHANGED_FILES=%%i

REM 高效部署策略
echo [INFO] 处理变更文件...

REM 上传后端文件（打包方式）
echo [INFO] 上传后端文件...
echo.

REM 由于Windows下tar使用不便，这里直接使用scp逐个上传
echo [INFO] 使用scp上传后端核心文件...
scp %SSH_OPTS% routes\kafka\kafka_generator_routes.py %REMOTE_USER%@%REMOTE_HOST%:%REMOTE_PATH%/routes/kafka/
scp %SSH_OPTS% app.py %REMOTE_USER%@%REMOTE_HOST%:%REMOTE_PATH%/
scp %SSH_OPTS% config.py %REMOTE_USER%@%REMOTE_HOST%:%REMOTE_PATH%/
scp %SSH_OPTS% requirements.txt %REMOTE_USER%@%REMOTE_HOST%:%REMOTE_PATH%/

REM 上传前端文件
if exist "frontend\dist" (
    echo [INFO] 上传前端构建文件...
    scp -r %SSH_OPTS% frontend\dist\* %REMOTE_USER%@%REMOTE_HOST%:%REMOTE_PATH%/frontend/dist/
)

echo [OK] 文件上传完成
echo.

REM SSH 执行远程备份和重启
echo [INFO] 远程备份并重启服务...
ssh %SSH_OPTS% %REMOTE_USER%@%REMOTE_HOST% "cd /project/wordToWord && bash -s" << 'ENDSSH'
    echo "=========================================="
    echo "  步骤 1: 备份现有项目"
    echo "=========================================="

    # 创建备份目录
    mkdir -p %BACKUP_DIR%

    # 检查今天是否已经有备份
    TODAY=$(date '+%Y%m%d')
    EXISTING_BACKUP=$(ls %BACKUP_DIR%/wordToWord_backup_${TODAY}_*.tar.gz 2>/dev/null | head -1)

    if [ -n "$EXISTING_BACKUP" ]; then
        BACKUP_SIZE=$(du -h "$EXISTING_BACKUP" | cut -f1)
        echo "⚠️  检测到今天已有备份："
        echo "   $(basename $EXISTING_BACKUP) (大小: $BACKUP_SIZE)"
        echo "ℹ️  跳过备份，直接重启服务..."
    else
        # 压缩备份当前项目
        echo "📦 正在备份项目到 %BACKUP_DIR%/wordToWord_backup_%TIMESTAMP%.tar.gz ..."
        cd /project
        tar -czf %BACKUP_DIR%/wordToWord_backup_%TIMESTAMP%.tar.gz \
            --exclude='node_modules' \
            --exclude='.venv' \
            --exclude='__pycache__' \
            --exclude='*.pyc' \
            --exclude='logs/*.log' \
            wordToWord/

        if [ \$? -eq 0 ]; then
            BACKUP_SIZE=\$(du -h %BACKUP_DIR%/wordToWord_backup_%TIMESTAMP%.tar.gz | cut -f1)
            echo "✅ 备份完成！大小: \$BACKUP_SIZE"
        else
            echo "⚠️  备份失败，继续部署..."
        fi
    fi

    # 保留最近5个备份，删除旧的
    echo "🧹 清理旧备份（保留最近5个）..."
    cd %BACKUP_DIR%
    ls -t wordToWord_backup_*.tar.gz 2>/dev/null | tail -n +6 | xargs rm -f 2>/dev/null
    REMAINING=\$(ls wordToWord_backup_*.tar.gz 2>/dev/null | wc -l)
    echo "   当前备份数量: \$REMAINING"

    echo ""
    echo "=========================================="
    echo "  步骤 2: 停止现有服务"
    echo "=========================================="

    cd %REMOTE_PATH%
    echo "   正在清理旧进程..."
    pkill -f "python app.py" 2>/dev/null || true
    pkill -f "vite" 2>/dev/null || true
    pkill -f "npm run" 2>/dev/null || true

    # 等待端口释放
    sleep 3

    # 如果端口仍被占用，强制清理
    if lsof -ti:5004 > /dev/null 2>&1; then
        echo "   端口 5004 仍被占用，强制清理..."
        lsof -ti:5004 | xargs kill -9 2>/dev/null || true
        sleep 2
    fi

    echo "✅ 进程已停止"
    ps -ef | grep -E "python|vite|node" | grep wordToWord | grep -v grep || echo "   确认：所有进程已清理"

    echo ""
    echo "=========================================="
    echo "  步骤 3: 启动新服务"
    echo "=========================================="

    # 激活虚拟环境
    source .venv/bin/activate

    # 启动后端
    echo "🚀 启动后端服务..."
    export PORT=5004
    nohup python app.py --host 0.0.0.0 > logs/backend.log 2>&1 &
    BACKEND_PID=$!
    echo "   后端 PID: $BACKEND_PID"

    sleep 3

    # 验证前端构建产物
    echo "🚀 验证前端构建产物..."
    if [ ! -f "frontend/dist/index.html" ]; then
        echo "   ⚠️  前端未构建，请在本地执行: cd frontend ^&^& npm run build"
    else
        echo "   ✅ 前端构建产物已存在（由 Nginx 提供）"

        # 修复 Nginx 访问权限
        echo "   🔧 修复 Nginx 访问权限..."
        chown -R root:root /project/wordToWord
        chmod 755 /project/wordToWord/
        chmod 755 /project/wordToWord/frontend/
        chmod -R 755 frontend/dist/
        chown -R www:www frontend/dist/
    fi

    # 确保 Nginx 配置正确
    echo "   🔧 检查并更新 Nginx 配置..."

    cp /tmp/nginx_5173.conf /www/server/panel/vhost/nginx/sql-formatter-5173.conf
    nginx -t && nginx -s reload
    echo "   ✅ Nginx 配置已更新"

    echo ""
    echo "=========================================="
    echo "  步骤 4: 验证服务状态"
    echo "=========================================="

    echo ""
    echo "📊 运行中的进程："
    ps -ef | grep "python app.py" | grep -v grep

    echo ""
    echo "📋 后端日志（最后15行）："
    echo "---"
    TODAY_LOG=$(ls -t logs/app_*.log 2>/dev/null | head -1)
    if [ -n "$TODAY_LOG" ] && [ -f "$TODAY_LOG" ]; then
        tail -15 "$TODAY_LOG"
    else
        if [ -f "logs/backend.log" ]; then
            tail -15 logs/backend.log
        else
            echo "   ⚠️  未找到日志文件"
        fi
    fi
    echo "---"

    echo ""
    echo "=========================================="
    echo "  ✅ 部署完成！"
    echo "=========================================="
    echo ""
    echo "📍 访问地址:"
    echo "   后端: http://8.146.228.47:5004"
    echo "   前端: http://8.146.228.47:5173 或 http://localhost:5173"
    echo ""
    echo "💾 备份位置:"
    echo "   %BACKUP_DIR%/wordToWord_backup_%TIMESTAMP%.tar.gz"
    echo ""
    echo "📝 查看日志命令:"
    echo "   ssh root@8.146.228.47 'tail -f /project/wordToWord/logs/backend.log'"
    echo "=========================================="
ENDSSH

echo.
echo ==========================================
echo   ✅ 本地部署脚本执行完成！
echo ==========================================
echo.
echo 提示：
echo   1. ✅ 已配置 SSH 免密登录，无需输入密码
echo   2. 等待远程服务器完成备份和重启（约10-15秒）
echo   3. 查看上方输出的日志确认服务是否正常
echo ==========================================
