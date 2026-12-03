#!/usr/bin/env python3
"""
北京 16 区天气数据抓取脚本
------------------------------------------------
默认数据源：Open-Meteo（免费、无需 API Key）
可选数据源：和风天气（设置 QWEATHER_KEY 环境变量后启用）

输出：data/weather.json —— 结构与前端 index.html 的 makeData() 兼容。

用法：
    python scripts/fetch_weather.py
环境变量：
    PROVIDER      open-meteo（默认） | qweather
    QWEATHER_KEY  和风天气 API Key（仅 PROVIDER=qweather 时需要）
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BEIJING_TZ = timezone(timedelta(hours=8))

# 与前端 index.html 保持一致的 16 区坐标（近似 GCJ-02 / 用于天气查询）
DISTRICTS = [
    {"name": "东城区", "lat": 39.9289, "lng": 116.4166},
    {"name": "西城区", "lat": 39.9152, "lng": 116.3556},
    {"name": "朝阳区", "lat": 39.9824, "lng": 116.4864},
    {"name": "海淀区", "lat": 39.9594, "lng": 116.2988},
    {"name": "丰台区", "lat": 39.8636, "lng": 116.2863},
    {"name": "石景山区", "lat": 39.9053, "lng": 116.2239},
    {"name": "通州区", "lat": 39.9026, "lng": 116.6587},
    {"name": "顺义区", "lat": 40.1301, "lng": 116.6536},
    {"name": "昌平区", "lat": 40.2181, "lng": 116.2312},
    {"name": "大兴区", "lat": 39.7268, "lng": 116.3382},
    {"name": "怀柔区", "lat": 40.3160, "lng": 116.6314},
    {"name": "平谷区", "lat": 40.1424, "lng": 117.1245},
    {"name": "密云区", "lat": 40.3765, "lng": 116.8384},
    {"name": "延庆区", "lat": 40.4563, "lng": 115.9746},
    {"name": "门头沟区", "lat": 39.9405, "lng": 116.0463},
    {"name": "房山区", "lat": 39.7464, "lng": 116.1430},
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
            req = urllib.request.Request(url, headers={"User-Agent": "BJ-Weather-Bot/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError("请求失败 %s : %s" % (url, last))


def fetch_open_meteo():
    """批量拉取 16 区的实况 / 逐小时 / 7日 / 空气质量，一次请求完成。"""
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
    }

    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "weather.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(output, fh, ensure_ascii=False, indent=2)

    print("[OK] 数据源=%s 区域数=%d 时间=%s" % (source, len(districts), output["updated_at"]))
    print("[OK] 已写入 %s" % out_path)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("[ERROR] %s" % exc, file=sys.stderr)
        sys.exit(1)
