#!/usr/bin/env python3
"""tenki.jp 静岡市葵区 1時間天気を curl で取得し、対象日の値を抜き出す（固定。編集しないこと）
使い方: python3 fetch_tenki.py YYYY-MM-DD   → 1行目に要約、2行目以降にJSON（judge入力 judge_input を含む）
"""
import sys, re, json, html, subprocess, datetime, time

URL = "https://tenki.jp/forecast/5/25/5010/22101/1hour.html"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
ROWS = {"hour": "hour", "weather": "weather", "temp": "temperature", "pop": "prob-precip",
        "precip": "precipitation", "hum": "humidity", "wind": "wind-speed"}

def get():
    err = ""
    for _ in range(3):
        r = subprocess.run(["curl", "-sS", "-L", "--compressed", "--max-time", "25", "-A", UA,
                            "-H", "Cache-Control: no-cache", "-w", "\n%{http_code}", URL], capture_output=True)
        body, _, code = r.stdout.decode("utf-8", "replace").rpartition("\n")
        if r.returncode == 0 and code.strip() == "200" and body:
            return body
        err = f"curl={r.returncode} http={code.strip() or '-'} {r.stderr.decode('utf-8','replace')[:150].strip()}"
        time.sleep(5)
    raise RuntimeError(err)

def cells(table, cls):
    m = re.search(r'<tr class="%s">(.*?)</tr>' % re.escape(cls), table, re.S)
    if not m:
        return []
    out = []
    for td in re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), re.S):
        p = re.search(r"<p[^>]*>(.*?)</p>", td, re.S) if cls == "weather" else None
        s = p.group(1) if p else td
        if cls == "weather" and not p:
            a = re.search(r'alt="([^"]*)"', td)
            s = a.group(1) if a else ""
        out.append(html.unescape(re.sub(r"<[^>]+>", "", s)).strip())
    return out

def num(s):
    try:
        return float(s)
    except Exception:
        return None

def tables(page):
    out = {}
    for t in re.findall(r'<table id="forecast-point-1h-[a-z]+" class="forecast-point-1h">(.*?)</table>', page, re.S):
        d = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", t)
        if not d:
            continue
        day = datetime.date(*map(int, d.groups()))
        cols = {k: cells(t, c) for k, c in ROWS.items()}
        hours = {}
        for i, h in enumerate(cols["hour"]):
            if not h.isdigit():
                continue
            v = {k: (cols[k][i] if i < len(cols[k]) else "") for k in ROWS if k != "hour"}
            rec = {"weather": v["weather"]}
            for k in ("temp", "pop", "precip", "hum", "wind"):
                rec[k] = num(v[k])
            hours[int(h)] = rec
        out[day] = hours
    return out

def main():
    target = datetime.date.fromisoformat(sys.argv[1])
    page = get()
    ann = re.search(r"(\d{1,2})日(\d{1,2}):(\d{2})発表", page)
    announce = ann.group(0) if ann else "不明"
    tb = tables(page)
    day = tb.get(target, {})
    prev = tb.get(target - datetime.timedelta(days=1), {})
    hrs = {}
    if 24 in prev:
        hrs[0] = prev[24]
    for h, v in day.items():
        if h < 24:
            hrs[h] = v
    def ok(h):
        v = hrs.get(h)
        return v is not None and all(v[k] is not None for k in ("temp", "pop", "precip", "hum", "wind")) and v["weather"]
    if not (ok(8) and ok(9)):
        print(f"NG 対象日{target}の8時・9時の値が取れません（発表 {announce}、ページ内の日付: {', '.join(str(d) for d in tb) or 'なし'}）")
        sys.exit(2)
    night = [h for h in range(0, 8) if h in hrs]
    eve = [h for h in range(17, 21) if h in hrs]
    night_rain = any((hrs[h]["precip"] or 0) > 0 or "雨" in hrs[h]["weather"] or "雪" in hrs[h]["weather"] for h in night)
    evening_rain = any((hrs[h]["pop"] or 0) >= 50 or (hrs[h]["precip"] or 0) > 0 or "雨" in hrs[h]["weather"] for h in eve)
    eve_pop = max([hrs[h]["pop"] or 0 for h in eve], default=0)
    def j(h):
        v = hrs[h]
        return {"weather": v["weather"], "temp": v["temp"], "pop": v["pop"], "precip": v["precip"], "hum": v["hum"], "wind": v["wind"]}
    res = {"announce": announce, "url": URL, "target": str(target),
           "night_hours": night, "evening_hours": eve,
           "night_rain": night_rain, "evening_rain": evening_rain, "evening_pop_max": int(eve_pop),
           "judge_input": {"month": target.month, "h8": j(8), "h9": j(9), "night_rain": night_rain},
           "rows": {h: hrs[h] for h in sorted(hrs) if h <= 9 or 17 <= h <= 20}}
    print(f"OK 発表 {announce} 対象日 {target} 夜雨={'有' if night_rain else '無'} 帰り雨={'有' if evening_rain else '無'}(最大{int(eve_pop)}%)")
    print(json.dumps(res, ensure_ascii=False))

if __name__ == "__main__":
    main()
