@echo off
chcp 65001 >nul
echo ============================================
echo  推送计划书到 GitHub 仓库 weather-website
echo ============================================
echo.
echo 仓库: https://github.com/shima686/weather-website
echo 内容: README.md（北京天气信息网站项目计划书）
echo.
cd /d "%~dp0"
git push -u origin main
echo.
if %ERRORLEVEL%==0 (
  echo [成功] 计划书已推送到仓库
  echo 打开 https://github.com/shima686/weather-website 查看
) else (
  echo [失败] 推送未成功，若提示认证请在弹出的窗口中完成 GitHub 登录
)
echo.
pause
