@echo off
chcp 65001 >nul
REM list_backups.bat - Windows版列出远程服务器上的备份文件列表

set REMOTE_USER=root
set REMOTE_HOST=8.146.228.47
set BACKUP_DIR=/project/backups

echo [INFO] 获取备份列表...

ssh -o LogLevel=ERROR -o StrictHostKeyChecking=no %REMOTE_USER%@%REMOTE_HOST% "ls -1t %BACKUP_DIR%/wordToWord_backup_*.tar.gz | head" > %TEMP%\backup_list.txt
type %TEMP%\backup_list.txt
del %TEMP%\backup_list.txt
