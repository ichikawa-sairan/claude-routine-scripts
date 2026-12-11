import math, sys, json
# 入力: JSON {"h8": {...}, "h9": {...}, "night_rain": bool}
# 各時刻: weather(str), temp(℃), pop(%), precip(mm/h), hum(%), wind(m/s)
d = json.loads(sys.argv[1])

def dew(t, rh):
    a, b = 17.62, 243.12
    g = math.log(max(rh, 1) / 100) + a * t / (b + t)
    return round(b * g / (a - g), 1)

hs = [d["h8"], d["h9"]]
for h in hs:
    h["dew"] = dew(h["temp"], h["hum"])

tmax = max(h["temp"] for h in hs)
tmin = min(h["temp"] for h in hs)
pop = max(h["pop"] for h in hs)
precip = max(h["precip"] for h in hs)
wind = max(h["wind"] for h in hs)
dewmax = max(h["dew"] for h in hs)
sunny = any("晴" in h["weather"] for h in hs)
snow = any("雪" in h["weather"] for h in hs)
wet = any(("雨" in h["weather"]) or h["precip"] > 0 for h in hs)

rules = [
    (precip >= 0.5 or pop >= 50 or wet, "バス推奨", "R1 雨（降水量0.5mm/h以上・降水確率50%以上・雨予報のいずれか）"),
    (snow or (d.get("night_rain") and tmin <= 2), "バス推奨", "R2 雪・路面凍結の恐れ"),
    (wind >= (5 if d.get("month") in (12, 1, 2) else 6), "バス推奨", "R3 強風（風速6m/s以上、12〜2月は5m/s以上）"),
    (tmin <= 3, "バス推奨", "R4 低温（気温3℃以下）"),
    (tmax >= 28, "バス推奨", "R5 高温（気温28℃以上）"),
    (sunny and tmax >= 26, "バス推奨", "R6 日差し（晴れ かつ 気温26℃以上）"),
    (dewmax >= 18, "バス推奨", "R7 蒸し暑さ（露点18℃以上）"),
    (True, "自転車可", "R8 上記どれにも当たらない"),
]
for cond, res, why in rules:
    if cond:
        break
print(json.dumps({"result": res, "rule": why, "h8": d["h8"], "h9": d["h9"],
                  "dew_max": dewmax}, ensure_ascii=False))
