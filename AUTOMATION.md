# 天气数据自动抓取 · 部署说明

本目录已配置 GitHub Actions，每 24 小时自动抓取北京 16 区天气数据并写回仓库的 `data/weather.json`（每天北京时间 08:00 执行一次）。

## 文件清单

| 文件 | 作用 |
|------|------|
| `.github/workflows/fetch-weather.yml` | 定时工作流：cron `0 0 * * *` 每天 UTC 00:00（北京时间 08:00）触发，抓取后自动提交数据 |
| `scripts/fetch_weather.py` | 抓取脚本，双数据源（Open-Meteo 免 Key / 和风天气可选） |
| `data/weather.json` | 抓取结果，含 16 区实况、逐小时、7 日预报、AQI |
| `index.html` | 网站前端（当前为演示数据，见文末接入说明） |

## 一、创建仓库并推送（关键步骤）

> 当前 GitHub 应用没有创建仓库的权限（返回 403），需要你**手动创建仓库**：

1. 打开 <https://github.com/new>，创建一个仓库，建议命名 `beijing-weather-website`。
   - 建议设为 **Public**（私有仓库的 Actions 分钟数有免费额度限制）。
   - **不要**勾选初始化 README / .gitignore（保持空仓库，推送更干净）。
2. 在本地把本项目目录推送上去（在本目录执行）：

```bash
git init
git add .
git commit -m "init: 北京天气网站与自动抓取"
git branch -M main
git remote add origin https://github.com/<你的用户名>/beijing-weather-website.git
git push -u origin main
```

## 二、开启工作流的写权限

工作流需要把抓取结果提交回仓库，需确认权限：

1. 进入仓库 → **Settings** → **Actions** → **General**。
2. 找到 **Workflow permissions**，选择 **Read and write permissions**。
3. 勾选 **Allow GitHub Actions to create and approve pull requests**（可选，非必需）。
4. 保存。

工作流文件中已声明 `permissions: contents: write`，与此处设置一致即可正常提交。

## 三、验证运行

1. 进入仓库 → **Actions** 标签页。
2. 左侧选择「抓取北京天气数据」工作流 → 点击 **Run workflow** 手动触发一次。
3. 运行成功后，`data/weather.json` 的 `updated_at` 会更新，且产生一条 `chore: 更新天气数据` 的提交。
4. 之后每天北京时间 08:00 会自动运行一次（GitHub 的定时任务在高峰时段可能有几分钟延迟，属正常现象）。

## 四、数据源说明

### 默认：Open-Meteo（无需 Key，开箱即用）
- 免费、无需注册，推送后立刻可跑。
- 覆盖实况、逐小时、7 日预报、空气质量。
- 后端脚本已在本机验证：成功抓取 16 区数据。

### 可选：和风天气（计划书主数据源，需申请 Key）
1. 到和风天气开放平台 <https://dev.qweather.com/> 注册并申请 Key（免费开发者版需确认接口权限）。
2. 在仓库 **Settings → Secrets and variables → Actions** 添加：
   - Secret：`QWEATHER_KEY` = 你的 Key
   - Variable：`PROVIDER` = `qweather`
3. 下次运行即切换为和风天气数据源。

> Key 只存放在 GitHub Secrets，脚本与前端都不会出现明文密钥。

## 五、常见问题

- **定时任务没触发？**  GitHub 对cron在高峰期会延迟数分钟；另外仓库若长期无活动，60 天后定时任务会被自动暂停，进入仓库点一下即可恢复。
- **提交失败？** 检查第二步的 Workflow permissions 是否为 Read and write。
- **抓取频率如何调整？** 当前为每天 1 次。若想更频繁，可修改 cron（如 `0 */6 * * *` 为每 6 小时、`*/15 * * * *` 为每 15 分钟）；若想进一步减少提交，可把数据写到独立分支（如 `data` 分支）。

## 六、前端接入真实数据（可选）

当前 `index.html` 使用演示数据。若想显示抓取到的真实数据，可在前端增加：

```javascript
fetch('data/weather.json?t=' + Date.now())
  .then(r => r.json())
  .then(d => { /* 用 d.districts 替换 makeData() 的演示数据 */ });
```

并移除页面上的「演示数据」横幅与角标。需要我直接改好的话，告诉我即可。
