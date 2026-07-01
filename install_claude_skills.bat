@echo off
chcp 65001 >nul
REM install_claude_skills.bat - Windows版 Claude Code Skills 安装脚本

echo ==========================================
echo   安装 Claude Code Skills (Windows版)
echo ==========================================
echo.

set SKILLS=superpowers gsd find-skills web-design-guidelines frontend-design agent-browser

echo [INFO] 开始安装 skills...

for %%s in (%SKILLS%) do (
    echo [INFO] 安装 skill: %%s
    npx @anthropic-ai/claude-code --dangerously-skip-permissions --bare -p "/skills install %%s"
    echo.
)

echo ==========================================
echo   ✅ 所有 skills 安装完成！
echo ==========================================
