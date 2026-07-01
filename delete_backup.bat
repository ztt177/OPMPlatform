@echo off
chcp 65001 >nul
REM delete_backup.bat - Windows版删除远程服务器上的指定备份文件
REM 用法: delete_backup.bat <备份文件名>
REM 示例: delete_backup.bat wordToWord_backup_20260507_154600.tar.gz

if "%1"=="" (
    echo 用法: %0 ^<备份文件名^>
    echo 示例: %0 wordToWord_backup_20260507_154600.tar.gz
    exit /b 1
)

set REMOTE_USER=root
set REMOTE_HOST=8.146.228.47
set BACKUP_DIR=/project/backups
set FILENAME=%1

ssh -o LogLevel=ERROR -o StrictHostKeyChecking=no %REMOTE_USER%@%REMOTE_HOST% "rm -f %BACKUP_DIR%/%FILENAME%"
if errorlevel 1 (
    echo [ERROR] 删除失败: %FILENAME%
    exit /b 1
) else (
    echo [OK] 删除成功: %FILENAME%
)
