#!/usr/bin/env python3
"""
全国天气数据抓取脚本
------------------------------------------------
覆盖全国 34 个省级行政区中心城市（直辖市 / 省会 / 自治区首府 / 中国香港 / 中国澳门 / 台北）。
默认数据源：Open-Meteo（免费、无需 API Key）
可选数据源：和风天气（设置 QWEATHER_KEY 环境变量后启用）

输出：data/weather.json —— 结构与前端 index.html 兼容（字段名 districts 保持不变）。

用法：
    python scripts/fetch_weather.py
环境变量：
    PROVIDER      open-meteo（默认） | qweather
    QWEATHER_KEY  和风天气 API Key（仅 PROVIDER=qweather 时需要）
"""

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8))

# 全国 34 个省级行政区中心城市坐标（用于天气查询与地图标记）
# 含 4 直辖市、27 省会/自治区首府、中国香港、中国澳门、台北
DISTRICTS = [
    {"name": "北京", "lat": 39.9042, "lng": 116.4074},
    {"name": "天津", "lat": 39.3434, "lng": 117.3616},
    {"name": "上海", "lat": 31.2304, "lng": 121.4737},
    {"name": "重庆", "lat": 29.5630, "lng": 106.5516},
    {"name": "石家庄", "lat": 38.0428, "lng": 114.5149},
    {"name": "太原", "lat": 37.8706, "lng": 112.5489},
    {"name": "呼和浩特", "lat": 40.8426, "lng": 111.7492},
    {"name": "沈阳", "lat": 41.8057, "lng": 123.4315},
    {"name": "长春", "lat": 43.8171, "lng": 125.3235},
    {"name": "哈尔滨", "lat": 45.8038, "lng": 126.5349},
    {"name": "南京", "lat": 32.0603, "lng": 118.7969},
    {"name": "杭州", "lat": 30.2741, "lng": 120.1551},
    {"name": "合肥", "lat": 31.8206, "lng": 117.2272},
    {"name": "福州", "lat": 26.0745, "lng": 119.2965},
    {"name": "南昌", "lat": 28.6829, "lng": 115.8582},
    {"name": "济南", "lat": 36.6512, "lng": 117.1201},
    {"name": "郑州", "lat": 34.7466, "lng": 113.6254},
    {"name": "武汉", "lat": 30.5928, "lng": 114.3055},
    {"name": "长沙", "lat": 28.2282, "lng": 112.9388},
    {"name": "广州", "lat": 23.1291, "lng": 113.2644},
    {"name": "南宁", "lat": 22.8170, "lng": 108.3665},
    {"name": "海口", "lat": 20.0442, "lng": 110.1999},
    {"name": "成都", "lat": 30.5728, "lng": 104.0668},
    {"name": "贵阳", "lat": 26.6470, "lng": 106.6302},
    {"name": "昆明", "lat": 25.0389, "lng": 102.7183},
    {"name": "拉萨", "lat": 29.6520, "lng": 91.1721},
    {"name": "西安", "lat": 34.3416, "lng": 108.9398},
    {"name": "兰州", "lat": 36.0611, "lng": 103.8343},
    {"name": "西宁", "lat": 36.6171, "lng": 101.7782},
    {"name": "银川", "lat": 38.4872, "lng": 106.2309},
    {"name": "乌鲁木齐", "lat": 43.8256, "lng": 87.6168},
    {"name": "中国香港", "lat": 22.3193, "lng": 114.1694},
    {"name": "中国澳门", "lat": 22.1987, "lng": 113.5439},
    {"name": "台北", "lat": 25.0330, "lng": 121.5654},
]

# WMO weather code -> 展示信息
WMO_MAP = {
    0:  ("sunny",   "晴"),
    1:  ("partly",  "晴间多云"),
    2:  ("partly",  "多云"),
    3:  ("overcast","阴"),
    45: ("overcast","雾"),
    48: ("overcast","冻雾"),
    51: ("rain",    "毛毛雨"),
    53: ("rain",    "毛毛雨"),
    55: ("rain",    "较强毛毛雨"),
    61: ("rain",    "小雨"),
    63: ("rain",    "中雨"),
    65: ("rain",    "大雨"),
    66: ("rain",    "冻雨"),
    67: ("rain",    "强冻雨"),
    71: ("snow",    "小雪"),
    73: ("snow",    "中雪"),
    75: ("snow",    "大雪"),
    77: ("snow",    "雪粒"),
    80: ("rain",    "阵雨"),
    81: ("rain",    "强阵雨"),
    82: ("rain",    "暴雨"),
    85: ("snow",    "阵雪"),
    86: ("snow",    "强阵雪"),
    95: ("rain",    "雷阵雨"),
    96: ("rain",    "雷阵雨伴冰雹"),
    99: ("rain",    "强雷暴伴冰雹"),
}

WIND_DIRS = ["北风", "东北风", "东风", "东南风", "南风", "西南风", "西风", "西北风"]


def wind_dir(deg):
    if deg is None:
        return "北风"
    return WIND_DIRS[int((deg + 22.5) % 360 // 45)]


def wmo(code):
    return WMO_MAP.get(code, ("overcast", "未知"))


def http_get_json(url, retries=3, timeout=20):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CN-Weather-Bot/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("请求失败 %s : %s" % (url, last))


def fetch_open_meteo():
    """批量拉取全国 34 城的实况 / 逐小时 / 7日 / 空气质量。"""
    lats = ",".join(str(d["lat"]) for d in DISTRICTS)
    lons = ",".join(str(d["lng"]) for d in DISTRICTS)

    forecast_params = urllib.parse.urlencode({
        "latitude": lats,
        "longitude": lons,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                   "precipitation,weather_code,wind_speed_10m,wind_direction_10m,surface_pressure,visibility",
        "hourly": "temperature_2m,precipitation_probability",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Shanghai",
        "forecast_days": 7,
    })
    air_params = urllib.parse.urlencode({
        "latitude": lats,
        "longitude": lons,
        "current": "us_aqi,pm2_5,pm10",
        "timezone": "Asia/Shanghai",
    })

    fc = http_get_json("https://api.open-meteo.com/v1/forecast?" + forecast_params)
    aq = http_get_json("https://air-quality-api.open-meteo.com/v1/air-quality?" + air_params)

    # 单坐标返回 dict，多坐标返回 list
    fc_list = fc if isinstance(fc, list) else [fc]
    aq_list = aq if isinstance(aq, list) else [aq]

    now_hour = datetime.now(BEIJING_TZ).hour
    week = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    results = []
    for i, district in enumerate(DISTRICTS):
        f = fc_list[i]
        a = aq_list[i] if i < len(aq_list) else {}
        cur = f.get("current", {})
        hourly = f.get("hourly", {})
        daily = f.get("daily", {})

        key, name = wmo(cur.get("weather_code"))
        aqi = int(a.get("current", {}).get("us_aqi") or 0)
        pm25 = round(a.get("current", {}).get("pm2_5") or 0)
        pm10 = round(a.get("current", {}).get("pm10") or 0)

        # 逐小时：从当前小时起取 8 个点（每 3 小时）
        hours = []
        times = hourly.get("time", [])
        temps = hourly.get("temperature_2m", [])
        pops = hourly.get("precipitation_probability", []) or []
        for step in range(8):
            idx = now_hour + step * 3
            if idx >= len(times):
                break
            hours.append({
                "time": times[idx][11:16],
                "temp": round(temps[idx]) if idx < len(temps) else 0,
                "pop": int(pops[idx]) if idx < len(pops) else 0,
            })

        # 未来 7 天
        days = []
        d_times = daily.get("time", [])
        d_codes = daily.get("weather_code", [])
        d_max = daily.get("temperature_2m_max", [])
        d_min = daily.get("temperature_2m_min", [])
        for j, dt in enumerate(d_times):
            dkey, dname = wmo(d_codes[j] if j < len(d_codes) else 0)
            label = "今天" if j == 0 else week[datetime.fromisoformat(dt).weekday()]
            days.append({
                "date": label,
                "key": dkey,
                "cond": dname,
                "hi": round(d_max[j]) if j < len(d_max) else 0,
                "lo": round(d_min[j]) if j < len(d_min) else 0,
            })

        results.append({
            "name": district["name"],
            "lat": district["lat"],
            "lng": district["lng"],
            "now": {
                "temp": round(cur.get("temperature_2m") or 0),
                "feels": round(cur.get("apparent_temperature") or 0),
                "humidity": round(cur.get("relative_humidity_2m") or 0),
                "wind": round((cur.get("wind_speed_10m") or 0) / 3.6 + 0.5),  # km/h -> 级(近似)
                "dir": wind_dir(cur.get("wind_direction_10m")),
                "pressure": round(cur.get("surface_pressure") or 0),
                "vis": round((cur.get("visibility") or 10000) / 1000),
                "condition": name,
                "key": key,
                "precipitation": cur.get("precipitation", 0),
            },
            "hourly": hours,
            "daily": days,
            "air": {"aqi": aqi, "pm25": pm25, "pm10": pm10},
        })
    return "Open-Meteo", results


def fetch_qweather():
    """和风天气数据源（可选）。需要 QWEATHER_KEY，免费版需到控制台确认接口权限。"""
    key = os.environ.get("QWEATHER_KEY", "").strip()
    if not key:
        raise RuntimeError("PROVIDER=qweather 时必须设置 QWEATHER_KEY")

    host = "https://api.qweather.com/v7"
    results = []
    for district in DISTRICTS:
        geo = http_get_json("https://geoapi.qweather.com/v2/city/lookup?" + urllib.parse.urlencode({
            "location": "%s,%s" % (district["lng"], district["lat"]),
            "key": key,
        }))
        loc = geo.get("location", [{}])[0]
        city_id = loc.get("id", "")
        if not city_id:
            continue

        now = http_get_json(host + "/weather/now?" + urllib.parse.urlencode({"location": city_id, "key": key}))
        air = http_get_json(host + "/air/now?" + urllib.parse.urlencode({"location": city_id, "key": key}))
        n = now.get("now", {})
        a = air.get("now", {})

        results.append({
            "name": district["name"],
            "lat": district["lat"],
            "lng": district["lng"],
            "now": {
                "temp": int(n.get("temp") or 0),
                "feels": int(n.get("feelsLike") or 0),
                "humidity": int(n.get("humidity") or 0),
                "wind": int(n.get("windScale") or 0),
                "dir": n.get("windDir", "北风"),
                "pressure": int(n.get("pressure") or 0),
                "vis": int(n.get("vis") or 0),
                "condition": n.get("text", ""),
                "key": "overcast",
                "precipitation": float(n.get("precip") or 0),
            },
            "hourly": [],
            "daily": [],
            "air": {
                "aqi": int(a.get("aqi") or 0),
                "pm25": int(a.get("pm2p5") or 0),
                "pm10": int(a.get("pm10") or 0),
            },
        })
    return "QWeather", results


def fetch_news(limit=12):
    """从中国天气网新闻页抓取天气新闻（公开信息，仅引用标题与链接，不转载正文）。

    抓取失败时返回空列表，不影响天气数据主流程。
    """
    url = "http://news.weather.com.cn/"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; CN-Weather-Bot/1.0)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8", "ignore")
    except Exception as exc:  # noqa: BLE001
        print("[WARN] 新闻抓取失败：%s" % exc, file=sys.stderr)
        return []

    # 匹配新闻详情页链接 + 锚文本标题（过滤过短、纯图片、导航类链接）
    pattern = re.compile(
        r'<a[^>]+href="(https?://news\.weather\.com\.cn/\d{4}/\d{2}/\d+\.shtml)"[^>]*>(.*?)</a>',
        re.I | re.S,
    )
    items = []
    seen = set()
    for href, inner in pattern.findall(html):
        title = re.sub(r"<[^>]*>", "", inner)  # 去掉 <img> 等标签
        title = re.sub(r"&nbsp;|\s+", " ", title).strip()
        title = re.sub(r"^(推荐|独家|视频|图集)\s*", "", title).strip()  # 去掉栏目标签
        if href in seen or len(title) < 8 or len(title) > 80:
            continue
        seen.add(href)
        # 从 URL 提取日期，如 /2026/12/4883950.shtml -> 2026-12
        m = re.search(r"/(\d{4})/(\d{2})/", href)
        date = "%s-%s" % (m.group(1), m.group(2)) if m else ""
        items.append({"title": title, "url": href, "date": date, "source": "中国天气网"})
        if len(items) >= limit:
            break

    print("[OK] 新闻抓取 %d 条" % len(items))
    return items


def main():
    provider = os.environ.get("PROVIDER", "open-meteo").lower()
    if provider == "qweather":
        source, districts = fetch_qweather()
    else:
        source, districts = fetch_open_meteo()

    if not districts:
        raise RuntimeError("未获取到任何数据")

    output = {
        "updated_at": datetime.now(BEIJING_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "source": source,
        "timezone": "Asia/Shanghai",
        "districts": districts,
        "news": fetch_news(),
    }

    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "weather.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False, indent=2)

    print("[OK] 数据源=%s 城市数=%d 时间=%s" % (source, len(districts), output["updated_at"]))
    print("[OK] 已写入 %s" % out_path)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("[ERROR] %s" % exc, file=sys.stderr)
        sys.exit(1)
