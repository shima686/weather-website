# 全国天气数据自动抓取 · 部署说明

本项目已配置两条 GitHub Actions 工作流，自动抓取数据并写回仓库的 `data/weather.json`，前端读取该文件，无需重新部署页面即可显示最新数据：

- **天气数据**：每 24 小时抓取全国 34 个省级行政区中心城市（每天北京时间 08:00）。
- **天气新闻**：每小时单独抓取一次（北京时间每小时 05 分），只更新新闻字段，不影响天气数据。

## 文件清单

| 文件 | 作用 |
|------|------|
| `.github/workflows/fetch-weather.yml` | 天气工作流：cron `0 0 * * *` 每天 UTC 00:00（北京时间 08:00）触发，抓取 34 城天气后自动提交 |
| `.github/workflows/fetch-news.yml` | 新闻工作流：cron `5 * * * *` 每小时 UTC 05 分触发，只抓新闻，与天气流共用 concurrency group 避免写冲突 |
| `scripts/fetch_weather.py` | 天气抓取脚本，双数据源（Open-Meteo 免 Key / 和风天气可选），覆盖全国 34 城 + 天气新闻 |
| `scripts/fetch_news.py` | 新闻增量更新脚本，复用 `fetch_news()`，只改 `news` 字段；无变化或抓取失败时不写文件 |
| `data/weather.json` | 抓取结果，含 34 城实况、逐小时、7 日预报、AQI 及 12 条天气新闻 |
| `index.html` | 网站前端（门户风格，自动加载真实数据，支持主题切换） |

覆盖城市：北京、天津、上海、重庆、石家庄、太原、呼和浩特、沈阳、长春、哈尔滨、南京、杭州、合肥、福州、南昌、济南、郑州、武汉、长沙、广州、南宁、海口、成都、贵阳、昆明、拉萨、西安、兰州、西宁、银川、乌鲁木齐、中国香港、中国澳门、台北。

## 一、仓库与在线地址

- 仓库：<https://github.com/shima686/weather-website>
- 在线站点：<https://shima686.github.io/weather-website/>
- 数据源 CDN：<https://cdn.jsdelivr.net/gh/shima686/weather-website@main/data/weather.json>

若需迁移到自己的仓库：

1. 打开 <https://github.com/new> 创建新仓库（建议 Public，不要勾选初始化文件）。
2. 在本目录执行：

```bash
git init
git add .
git commit -m "init: 全国天气网站与自动抓取"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

3. 修改 `index.html` 中的 `DATA_URL`，把仓库名替换成自己的。

## 二、开启工作流的写权限

工作流需要把抓取结果提交回仓库：

1. 仓库 → **Settings** → **Actions** → **General**。
2. **Workflow permissions** 选择 **Read and write permissions**。
3. 保存。

工作流文件中已声明 `permissions: contents: write`，与此处设置一致即可正常提交。

## 三、开启 GitHub Pages

1. 仓库 → **Settings** → **Pages**。
2. **Build and deployment → Source** 选 **Deploy from a branch**。
3. Branch 选 `main`，Folder 选 **`/ (root)`**，保存。
4. 约 1–2 分钟后，访问 `https://<用户名>.github.io/<仓库名>/`。

> 注意：GITHUB_TOKEN 提交不会触发 Pages 重新构建。本项目通过 jsDelivr CDN 读取数据，因此数据每 24 小时更新无需重建页面。

## 四、验证运行

1. 仓库 → **Actions** 标签页。
2. 选择「抓取全国天气数据」→ **Run workflow**，验证天气抓取；成功后 `updated_at` 更新，产生 `chore: 更新天气数据` 提交。
3. 选择「抓取天气新闻（每小时）」→ **Run workflow**，验证新闻抓取；若新闻无变化会提示跳过提交（属正常）。
4. 之后天气每天北京时间 08:00、新闻每小时 05 分自动运行（GitHub 定时任务在高峰时段可能延迟几分钟，属正常现象）。

## 五、数据源说明

### 默认：Open-Meteo（无需 Key，开箱即用）
- 免费、无需注册，推送后立刻可跑。
- 覆盖实况、逐小时、7 日预报、空气质量。
- 已在本地验证：成功抓取全国 34 城数据。

### 天气新闻（每小时自动更新）
- 从中国天气网新闻页（`news.weather.com.cn`）引用最新 12 条天气新闻的**标题与链接**（公开信息，不转载正文），写入 `data/weather.json` 的 `news` 字段。
- **独立工作流** `fetch-news.yml` 每小时自动抓取一次（北京时间每小时 05 分），只更新新闻，不改天气数据。
- 新闻无变化时跳过写入、不产生空提交；抓取失败时保留原有新闻。
- 与天气工作流共用 `concurrency: weather-fetch` group，两者串行执行，不会同时写同一文件。
- 前端「天气新闻」板块按日期降序展示，点击标题跳转中国天气网原文。

### 可选：和风天气（需申请 Key）
1. 到和风天气开放平台 <https://dev.qweather.com/> 注册并申请 Key（免费开发者版需确认接口权限）。
2. 在仓库 **Settings → Secrets and variables → Actions** 添加：
   - Secret：`QWEATHER_KEY` = 你的 Key
   - Variable：`PROVIDER` = `qweather`
3. 下次运行即切换为和风天气数据源。

> Key 只存放在 GitHub Secrets，脚本与前端都不会出现明文密钥。

## 六、常见问题

- **定时任务没触发？** GitHub 对 cron 在高峰期会延迟数分钟；另外仓库若长期无活动，60 天后定时任务会被自动暂停，进入仓库点一下即可恢复。
- **提交失败？** 检查第二步的 Workflow permissions 是否为 Read and write。
- **抓取频率如何调整？** 当前为每天 1 次。若想更频繁，可修改 cron（如 `0 */6 * * *` 为每 6 小时、`*/15 * * * *` 为每 15 分钟）；注意前端的刷新间隔与过期阈值（`age>25*60`）也需同步调整。
- **数据如何更新到页面？** 前端每 24 小时自动从 jsDelivr CDN 拉取 `weather.json`，也可点击导航栏「刷新」立即获取。

## 七、地图合规说明

- 地图使用**腾讯地图 GL JS**，采用 GCJ-02 坐标系，前端不携带任何明文 Key（代理模式）。
- 中国香港、中国澳门、台北作为中国的省级行政区城市展示，领土表达符合国家标准。
- 未使用 Google Maps、Mapbox、OSM 海外瓦片等无资质来源。
