#!/usr/bin/env python3
"""昼休みダイジェスト 取得・抽出スクリプト（固定。編集しないこと）
使い方:
  python3 fetch_digest.py fetch WINDOW_START PREV_IDS   → candidates.json を出力し、要約が必要な記事を表示
      WINDOW_START: YYYY-MM-DD（手順0の window_start）
      PREV_IDS: memoryの「前回配信済みID」（カンマ区切り。無ければ "-"）
  python3 fetch_digest.py apply                         → candidates.json と descs.json から items.json を出力
      descs.json: {"記事ID": "要約", ...}（fetch で「要約が必要」と表示された記事だけでよい）
"""
import sys, re, json, html, time, datetime, subprocess, zoneinfo
import xml.etree.ElementTree as ET

JST = zoneinfo.ZoneInfo("Asia/Tokyo")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SRC = {
    "top": "https://www.watch.impress.co.jp/",
    "ipw": "https://www.watch.impress.co.jp/data/rss/1.0/ipw/feed.rdf",
    "iw": "https://internet.watch.impress.co.jp/data/rss/1.0/iw/feed.rdf",
    "wf": "https://forest.watch.impress.co.jp/data/rss/1.0/wf/feed.rdf",
    "rank": "https://www.watch.impress.co.jp/docs/static/ranking/ipw/",
    "hot": "https://b.hatena.ne.jp/hotentry/all.rss",
    "tg": "https://togetter.com/ranking",
}
LABEL = {"top": "トップページ", "ipw": "本体RSS", "iw": "IW RSS", "wf": "窓の杜RSS", "rank": "ランキング", "hot": "ホットエントリー", "tg": "Togetter"}
NS = {"rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rss": "http://purl.org/rss/1.0/",
      "dc": "http://purl.org/dc/elements/1.1/", "hatena": "http://www.hatena.ne.jp/info/xmlns#"}
ART = re.compile(r"^https://([a-z]+\.watch\.impress\.co\.jp)/docs/(?!common/).+/(\d{6,})\.html$")
SUMMARY_MAX = 110
BOILER = re.compile(r"^(このコーナーでは|本コーナーでは|本連載では|この連載では)")

def lead(desc):
    """原文の先頭から文単位でSUMMARY_MAX字以内に収まる分を返す。収まらない・定型文なら空"""
    if not desc or BOILER.match(desc):
        return ""
    out = ""
    for sen in re.findall(r"[^。]+。?", desc):
        if len(out + sen) > SUMMARY_MAX:
            break
        out += sen
    return out if len(out) >= 30 else ""

def get(url, tries=2):
    for i in range(tries):
        r = subprocess.run(["curl", "-sS", "-L", "--compressed", "--max-time", "25", "-A", UA, "-w", "\n%{http_code}", url],
                           capture_output=True)
        out = r.stdout.decode("utf-8", "replace")
        body, _, code = out.rpartition("\n")
        if r.returncode == 0 and code.strip() == "200" and body:
            return body
        time.sleep(3)
    raise RuntimeError(f"{url}: curl={r.returncode} http={code.strip() or '-'} {r.stderr.decode('utf-8','replace')[:120].strip()}")

def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    return re.sub(r"\s+", " ", s).strip()

def absu(u):
    u = html.unescape(u.strip())
    if u.startswith("/"):
        u = "https://www.watch.impress.co.jp" + u
    return u.split("?")[0].split("#")[0]

def pdate(s):
    try:
        d = datetime.datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=JST)
    except Exception:
        return None

def parse_rss(text):
    root = ET.fromstring(text.encode("utf-8"))
    out = []
    for it in root.findall("rss:item", NS):
        out.append({"title": clean(it.findtext("rss:title", "", NS)), "url": absu(it.findtext("rss:link", "", NS)),
                    "desc": clean(it.findtext("rss:description", "", NS)), "date": it.findtext("dc:date", "", NS).strip()})
    return out

def parse_list(text):
    """Impress系の一覧（<p class="title"><a href=...>タイトル</a></p><p class="date">）を掲載順に"""
    out, seen = [], set()
    for u, t, d in re.findall(r'<p class="title"><a href="([^"]+)"[^>]*>(.*?)</a></p>(?:\s*<p class="date">([^<]*)</p>)?', text, re.S):
        u = absu(u)
        m = ART.match(u)
        if not m or m.group(2) in seen:
            continue
        seen.add(m.group(2))
        out.append({"url": u, "title": clean(t), "shown": d.strip()})
    return out

def article(url):
    t = get(url)
    m = re.search(r'<meta property="article:published_time" content="([^"]+)"', t) or re.search(r'"datePublished"\s*:\s*"([^"]+)"', t)
    d = re.search(r'<meta property="og:description" content="([^"]*)"', t)
    ti = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    return {"date": m.group(1) if m else "", "desc": clean(d.group(1)) if d else "", "title": clean(ti.group(1)) if ti else ""}

def parse_hot(text):
    root = ET.fromstring(text.encode("utf-8"))
    seq = root.find("rss:channel/rss:items/rdf:Seq", NS)
    order = [li.get("{%s}resource" % NS["rdf"]) for li in seq.findall("rdf:li", NS)]
    info = {}
    for it in root.findall("rss:item", NS):
        link = it.findtext("rss:link", "", NS).strip()
        info[link] = {"url": link, "title": clean(it.findtext("rss:title", "", NS)),
                      "image": (it.findtext("hatena:imageurl", "", NS) or "").strip()}
    return [info.get(u, {"url": u}) for u in order]

def parse_tg(text):
    def rows(part):
        out = []
        for blk in re.split(r'<li class="', part)[1:]:
            a = re.search(r'<a href="(?:https://togetter\.com)?/li/(\d+)" title="([^"]*)"', blk)
            if not a:
                continue
            pv = re.search(r'class="view_str"><span>([\d,]+)</span>', blk)
            age = re.search(r'<time[^>]*>([^<]+)</time>', blk)
            out.append({"url": f"https://togetter.com/li/{a.group(1)}", "title": clean(a.group(2)),
                        "pv": pv.group(1).replace(",", "") if pv else "", "age": age.group(1).strip() if age else ""})
        return out
    i = text.find("<span>リアルタイムランキング</span>")
    j = text.find("<span>24時間ランキング</span>")
    if i < 0 or j < 0:
        raise RuntimeError("Togetter: ランキング見出しが見つからない")
    return {"realtime": rows(text[i:j])[:10], "daily": rows(text[j:])[:10]}

def fetch(window_start, prev):
    now = datetime.datetime.now(JST)
    ws = datetime.datetime.fromisoformat(window_start).replace(tzinfo=JST)
    prev = set(re.findall(r"\d{6,}", prev))
    raw, fail = {}, {}
    for k, u in SRC.items():
        try:
            raw[k] = get(u)
        except Exception as e:
            fail[k] = str(e)
    rss, notes = {}, []
    for k in ("ipw", "iw", "wf"):
        if k in raw:
            try:
                rss[k] = parse_rss(raw[k])
                ds = sorted(x["date"] for x in rss[k] if x["date"])
                notes.append(f"{LABEL[k]}: {len(rss[k])}件 {ds[0][5:16] if ds else '-'}〜{ds[-1][5:16] if ds else '-'}")
            except Exception as e:
                fail[k] = f"解析失敗 {e}"
    top = parse_list(raw["top"].split('<article role="main">', 1)[-1].split("</article>", 1)[0]) if "top" in raw else []
    rank = []
    if "rank" in raw:
        p = raw["rank"].split("最新記事</p>", 1)
        rank = parse_list(p[1].split("</ul>", 1)[0]) if len(p) == 2 else []
    hot, tg = [], {"realtime": [], "daily": []}
    try:
        hot = parse_hot(raw["hot"]) if "hot" in raw else []
    except Exception as e:
        fail["hot"] = f"解析失敗 {e}"
    try:
        tg = parse_tg(raw["tg"]) if "tg" in raw else tg
    except Exception as e:
        fail["tg"] = f"解析失敗 {e}"

    cand = {}  # url -> record
    for k in ("ipw", "iw", "wf"):
        for x in rss.get(k, []):
            if x["url"] not in cand:
                cand[x["url"]] = {**x, "src": k}
    top_urls = [x["url"] for x in top]
    extra = [x for x in top if x["url"] not in cand] + [x for x in rank if x["url"] not in cand and x["url"] not in top_urls]
    rank_new = {x["url"] for x in rank if x["url"] not in cand and x["url"] not in top_urls}
    checked, skipped = [], 0
    ws_day = ws.date()
    for x in extra:
        sd = re.match(r"(\d{4})/(\d{1,2})/(\d{1,2})", x.get("shown", ""))
        if sd and datetime.date(*map(int, sd.groups())) < ws_day - datetime.timedelta(days=1):
            skipped += 1
            continue
        try:
            a = article(x["url"])
            time.sleep(0.5)
        except Exception as e:
            notes.append(f"記事ページ取得失敗 {x['url']}: {e}")
            continue
        cand[x["url"]] = {"title": x["title"] or a["title"], "url": x["url"], "desc": a["desc"], "date": a["date"],
                          "src": "rank" if x["url"] in rank_new else "page"}
        checked.append(x["url"])
    top_title = {x["url"]: x["title"] for x in top}
    for c in cand.values():  # トップページ掲載記事はトップページの表記のタイトルを使う
        if top_title.get(c["url"]):
            c["title"] = top_title[c["url"]]
    for c in cand.values():  # RSSのdescriptionが空なら記事ページから補う
        if not c["desc"] and c["src"] in ("ipw", "iw", "wf"):
            try:
                c["desc"] = article(c["url"])["desc"]
                time.sleep(0.5)
            except Exception:
                pass

    inwin, outwin = [], []
    for c in cand.values():
        d = pdate(c["date"])
        m = ART.match(c["url"])
        c["id"] = m.group(2) if m else c["url"]
        if d and ws <= d <= now + datetime.timedelta(minutes=10):
            inwin.append(c)
        elif c["url"] in checked:
            outwin.append(f"{c['id']}({d.strftime('%m-%d') if d else '日付不明'})")
    pos = {u: i for i, u in enumerate(top_urls)}
    ontop = sorted([c for c in inwin if c["url"] in pos], key=lambda c: pos[c["url"]])
    rest = sorted([c for c in inwin if c["url"] not in pos], key=lambda c: pdate(c["date"]), reverse=True)
    news = []
    for c in ontop + rest:
        news.append({"id": c["id"], "url": c["url"], "title": c["title"], "desc": c["desc"], "date": c["date"],
                     "seen": c["id"] in prev, "cat": "top" if c["url"] in pos else c["src"]})
    json.dump({"window_start": window_start, "news": news, "hotentry": hot, "togetter": tg},
              open("candidates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    cnt = {k: sum(1 for n in news if n["cat"] == k) for k in ("top", "iw", "wf", "ipw", "rank", "page")}
    print(f"ニュース{len(news)}件・既出{sum(n['seen'] for n in news)}（トップページ{cnt['top']}＋IW RSS{cnt['iw']}＋窓の杜RSS{cnt['wf']}＋本体RSS{cnt['ipw']}＋ランキング新規{cnt['rank']}"
          + (f"＋その他{cnt['page']}" if cnt["page"] else "") + "）")
    print(f"HE{len(hot)}件（タイトル取得{sum(1 for h in hot if h.get('title'))}件）・TG{len(tg['realtime'])}＋{len(tg['daily'])}件")
    print(f"記事ページ確認{len(checked)}件（表示日付が古く確認省略{skipped}件）・対象外確認ID: {', '.join(outwin) or 'なし'}")
    for n in notes:
        print("  " + n)
    for k, e in fail.items():
        print(f"FAIL {LABEL[k]}: {e}")
    print("\n--- 要約が必要な記事（原文の先頭%d字以内で文が切れない・空・定型文のもの。ID|タイトル|description） ---" % SUMMARY_MAX)
    for n in news:
        if not lead(n["desc"]):
            print(f"{n['id']}|{n['title']}|{n['desc'] or '(なし)'}")

def apply():
    c = json.load(open("candidates.json", encoding="utf-8"))
    try:
        descs = json.load(open("descs.json", encoding="utf-8"))
    except FileNotFoundError:
        descs = {}
    items, missing = [], []
    for n in c["news"]:
        d = descs.get(n["id"]) or lead(n["desc"])
        if not d or len(d) > SUMMARY_MAX + 40:
            missing.append(n["id"])
        items.append({"url": n["url"], "title": n["title"], "desc": d, "seen": n["seen"]})
    date = datetime.datetime.now(JST).date().isoformat()
    json.dump({"date": date, "items": items, "hotentry": c["hotentry"], "togetter": c["togetter"]},
              open("items.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"items.json: ニュース{len(items)}件")
    if missing:
        print("WARNING: 要約が未作成または長すぎる記事ID:", ", ".join(missing))

if __name__ == "__main__":
    if sys.argv[1:2] == ["fetch"]:
        fetch(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "-")
    elif sys.argv[1:2] == ["apply"]:
        apply()
    else:
        print(__doc__)
