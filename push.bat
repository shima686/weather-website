@echo off
chcp 65001 >nul
echo ============================================
echo  推送北京天气网站项目到 GitHub 仓库 weather-website
echo ============================================
echo.
echo 仓库: https://github.com/shima686/weather-website
echo 内容: 计划书(README) + 前端 + 抓取脚本 + Actions 工作流 + 数据
echo.
cd /d "%~dp0"
git push -u origin main
echo.
if %ERRORLEVEL%==0 (
  echo [成功] 项目已推送到仓库
  echo 打开 https://github.com/shima686/weather-website 查看
  echo 记得: Settings - Actions - General - Workflow permissions 改为 Read and write
) else (
  echo [失败] 推送未成功，若提示认证请在弹出的窗口中完成 GitHub 登录
)
echo.
pause
