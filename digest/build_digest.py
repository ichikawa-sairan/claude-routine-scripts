#!/usr/bin/env python3
"""昼休みダイジェスト HTML生成スクリプト（固定。編集しないこと）
使い方: python3 build_digest.py items.json  → digestYYYYMMDD.html を出力
items.json: {"date":"YYYY-MM-DD","items":[{"url":"...","title":"...","desc":"...","seen":false}, ...]}
items の並び順がそのまま表示順。タグ・連番・はてブバッジ・件数・エスケープはすべてスクリプトが処理する。
"""
import json, sys, html, datetime, re
from urllib.parse import urlparse, quote

TAGS = {
    "www.watch.impress.co.jp": ("impress", "Impress Watch"),
    "internet.watch.impress.co.jp": ("internet", "INTERNET Watch"),
    "pc.watch.impress.co.jp": ("pcwatch", "PC Watch"),
    "av.watch.impress.co.jp": ("avwatch", "AV Watch"),
    "car.watch.impress.co.jp": ("carwatch", "Car Watch"),
    "game.watch.impress.co.jp": ("gamewatch", "GAME Watch"),
    "travel.watch.impress.co.jp": ("travelwatch", "Travel Watch"),
    "forest.watch.impress.co.jp": ("forest", "窓の杜"),
}

# サムネイル画像のサイトコード（asset.watch.impress.co.jp/img/{code}/list/{ID上4桁}/{ID下3桁}/list.jpg）
THUMB = {
    "www.watch.impress.co.jp": "ipw",
    "internet.watch.impress.co.jp": "iw",
    "pc.watch.impress.co.jp": "pcw",
    "av.watch.impress.co.jp": "avw",
    "forest.watch.impress.co.jp": "wf",
}

HEAD = r"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Impress Watch 昼休みダイジェスト</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@500;700;900&family=Noto+Sans+JP:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #f4f6f8;
    --surface: #ffffff;
    --surface-hover: #eef1f5;
    --ink: #1c2531;
    --ink-muted: #5c6675;
    --ink-faint: #9aa3af;
    --rule: #e2e6eb;
    --accent-impress: #2f5fa8;
    --accent-impress-bg: #e8eefa;
    --accent-internet: #b85c26;
    --accent-internet-bg: #faece1;
    --accent-pc: #2d6a8f; --accent-pc-bg: #e0eef5;
    --accent-av: #6a4c93; --accent-av-bg: #ede7f6;
    --accent-car: #2f7d4f; --accent-car-bg: #e4f3ea;
    --accent-game: #b8315f; --accent-game-bg: #fbe4ec;
    --accent-travel: #9c6b1f; --accent-travel-bg: #f6eedb;
    --accent-forest: #0f7a72; --accent-forest-bg: #dcf1ee;
    --seen: #ffffff; --seen-bg: #556070;
    --accent-hb: #ffffff; --accent-hb-bg: #00a4de;
    --link-hover: #1c4682;
    --visited: #8a7bb5;
    --item-gap: 24px;
    --title-line-height: 1.35;
    --desc-line-height: 1.5;
    --content-width: 700px;
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --bg: #14181f; --surface: #1b212b; --surface-hover: #232a35; --ink: #e7eaef;
      --ink-muted: #a3acb9; --ink-faint: #6d7684; --rule: #2b323d;
      --accent-impress: #8fb4e6; --accent-impress-bg: #202d42;
      --accent-internet: #e6a06c; --accent-internet-bg: #3a2a1c; --link-hover: #b7d2f2;
      --accent-pc: #8cc4e3; --accent-pc-bg: #1c3140;
      --accent-av: #b9a2e0; --accent-av-bg: #2c2440;
      --accent-car: #7fcf9f; --accent-car-bg: #1d3326;
      --accent-game: #ef8fb0; --accent-game-bg: #3d1d29;
      --accent-travel: #e3bd78; --accent-travel-bg: #3a2f1a;
      --accent-forest: #7fd3c9; --accent-forest-bg: #17332f; --seen: #1c2531; --seen-bg: #c3ccd8;
      --accent-hb: #ffffff; --accent-hb-bg: #0a8cc0;
      --visited: #9a8cc4;
    }
  }
  :root[data-theme="dark"] {
    --bg: #14181f; --surface: #1b212b; --surface-hover: #232a35; --ink: #e7eaef;
    --ink-muted: #a3acb9; --ink-faint: #6d7684; --rule: #2b323d;
    --accent-impress: #8fb4e6; --accent-impress-bg: #202d42;
    --accent-internet: #e6a06c; --accent-internet-bg: #3a2a1c; --link-hover: #b7d2f2;
    --accent-pc: #8cc4e3; --accent-pc-bg: #1c3140;
    --accent-av: #b9a2e0; --accent-av-bg: #2c2440;
    --accent-car: #7fcf9f; --accent-car-bg: #1d3326;
    --accent-game: #ef8fb0; --accent-game-bg: #3d1d29;
    --accent-travel: #e3bd78; --accent-travel-bg: #3a2f1a;
    --accent-forest: #7fd3c9; --accent-forest-bg: #17332f; --seen: #1c2531; --seen-bg: #c3ccd8;
    --accent-hb: #ffffff; --accent-hb-bg: #0a8cc0;
    --visited: #9a8cc4;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink); font-family: "Noto Sans JP", "Hiragino Kaku Gothic ProN", "Yu Gothic", sans-serif; -webkit-font-smoothing: antialiased; }
  .page { max-width: var(--content-width); margin: 0 auto; padding: 56px 24px 80px; }
  header.masthead { margin-bottom: 0; padding-bottom: 20px; }
  .tabs { display: flex; flex-wrap: wrap; gap: 4px; border-bottom: 1px solid var(--rule); margin-bottom: 32px; }
  .tab { appearance: none; background: none; border: 0; border-bottom: 2px solid transparent; margin-bottom: -1px; padding: 10px 14px; font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif; font-weight: 700; font-size: 0.95rem; color: var(--ink-muted); cursor: pointer; }
  .tab:hover { color: var(--ink); }
  .tab[aria-selected="true"] { color: var(--ink); border-bottom-color: var(--accent-impress); }
  .tab .n { font-weight: 500; font-size: 0.8rem; color: var(--ink-faint); margin-left: 4px; }
  .tab:focus-visible { outline: 2px solid var(--accent-impress); outline-offset: 2px; border-radius: 3px; }
  .panel[hidden] { display: none; }
  .thumb.fav { display: flex; align-items: center; justify-content: center; }
  .thumb.fav img { width: 28px; height: 28px; border-radius: 4px; }
  .eyebrow { font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif; font-weight: 700; font-size: 0.8rem; letter-spacing: 0.14em; color: var(--ink-muted); text-transform: uppercase; word-break: keep-all; }
  h1 { font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif; font-weight: 900; font-size: clamp(1.6rem, 4vw, 2.1rem); line-height: 1.3; margin: 8px 0 12px; text-wrap: balance; }
  .meta { display: flex; flex-wrap: wrap; gap: 8px 16px; font-size: 0.9rem; color: var(--ink-muted); align-items: center; }
  .meta .dot { color: var(--ink-faint); }
  ol.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: var(--item-gap); }
  li.item { display: grid; grid-template-columns: 2.2rem 60px 1fr; column-gap: 14px; align-items: start; }
  li.item.nothumb { grid-template-columns: 2.2rem 1fr; }
  .thumb { display: block; width: 60px; height: 60px; object-fit: cover; border-radius: 6px; background: var(--surface-hover); margin-top: 2px; }
  .index { font-variant-numeric: tabular-nums; font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif; font-weight: 700; font-size: 0.95rem; color: var(--ink-faint); padding-top: 3px; }
  .item-body { display: flex; flex-direction: column; gap: 0px; }
  .tag { justify-self: start; display: inline-flex; width: fit-content; align-items: center; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.04em; padding: 2px 8px; border-radius: 3px; margin-bottom: 2px; }
  .tag.impress { color: var(--accent-impress); background: var(--accent-impress-bg); }
  .tag.internet { color: var(--accent-internet); background: var(--accent-internet-bg); }
  .tag.pcwatch { color: var(--accent-pc); background: var(--accent-pc-bg); }
  .tag.avwatch { color: var(--accent-av); background: var(--accent-av-bg); }
  .tag.carwatch { color: var(--accent-car); background: var(--accent-car-bg); }
  .tag.gamewatch { color: var(--accent-game); background: var(--accent-game-bg); }
  .tag.travelwatch { color: var(--accent-travel); background: var(--accent-travel-bg); }
  .tag.forest { color: var(--accent-forest); background: var(--accent-forest-bg); }
  .tag.site { color: var(--ink-muted); background: var(--surface-hover); font-weight: 500; letter-spacing: 0; }
  .tag.pv { color: var(--ink-muted); background: var(--surface-hover); font-variant-numeric: tabular-nums; }
  .sub-h { font-family: "Zen Kaku Gothic New", "Noto Sans JP", sans-serif; font-weight: 700; font-size: 1rem; color: var(--ink); margin: 0 0 18px; }
  .sub-h + .list + .sub-h, .list + .sub-h { margin-top: 44px; }
  .age { font-size: 0.75rem; color: var(--ink-faint); font-variant-numeric: tabular-nums; }
  .labels { display: flex; align-items: center; gap: 6px; margin-bottom: 2px; }
  .labels .tag { margin-bottom: 0; }
  .hb { display: inline-flex; align-items: center; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.04em; padding: 2px 8px; border-radius: 6px; color: var(--accent-hb); background: var(--accent-hb-bg); text-decoration: none; font-variant-numeric: tabular-nums; }
  .hb[hidden] { display: none; }
  .hb.zero { color: var(--ink-faint); background: transparent; padding-left: 2px; }
  .hb:hover { text-decoration: underline; }
  .tag.seen { color: var(--seen); background: var(--seen-bg); }
  .title a { font-size: 1.08rem; font-weight: 700; line-height: var(--title-line-height); color: var(--ink); text-decoration: none; text-wrap: balance; background-image: linear-gradient(currentColor, currentColor); background-size: 0% 1px; background-position: 0 100%; background-repeat: no-repeat; transition: background-size 0.15s ease, color 0.15s ease; }
  .title a:visited { color: var(--visited); }
  .title a:hover, .title a:focus-visible { color: var(--link-hover); background-size: 100% 1px; }
  .title a:focus-visible { outline: 2px solid var(--accent-impress); outline-offset: 3px; border-radius: 2px; }
  .desc { font-size: 0.88rem; font-weight: 400; line-height: var(--desc-line-height); color: var(--ink-muted); max-width: 100%; }
  footer.note { margin-top: 56px; padding-top: 24px; border-top: 1px solid var(--rule); font-size: 0.8rem; color: var(--ink-faint); line-height: 1.8; }
  @media (prefers-reduced-motion: reduce) { .title a { transition: none; } }
  @media (max-width: 480px) { li.item { grid-template-columns: 1.6rem 48px 1fr; column-gap: 10px; } li.item.nothumb { grid-template-columns: 1.6rem 1fr; } .thumb { width: 48px; height: 48px; } .page { padding: 40px 18px 64px; } }
</style></head><body>
<div class="page">
  <header class="masthead">
    <div class="eyebrow">Impress Watch &nbsp;/&nbsp; Internet Watch &nbsp;/&nbsp; 窓の杜 &nbsp;/&nbsp; はてブ &nbsp;/&nbsp; Togetter</div>
    <h1>昼休みダイジェスト</h1>
    <div class="meta">
"""

MID = r"""      <span class="dot">・</span>
      <span>__COUNT__</span>
      <span class="dot">・</span>
      <span>掲載順＋更新順</span>
    </div>
  </header>

"""

FOOT = r"""  <footer class="note">
    取得元：Impress Watchトップページ、Impress Watch本体・INTERNET Watch・窓の杜のRSS、Impress Watchランキングページの「最新記事」欄。並び順：トップページの掲載順を優先し、それ以外は公開日時が新しい順で続けています。対象は前回配信日〜当日の公開分（日曜・祝日・年末年始は配信を休み、休み明けにその期間の記事を含めています）。前回のダイジェストに載せた記事には「既出」と表示しています。キーワードによる絞り込みは行っていません。Togetterはランキングページの取得時点のリアルタイム・24時間ランキング（閲覧数・経過時間も取得時点）です。はてブ ホットエントリーは総合人気エントリーの取得時点の掲載順で、タイトル・サムネイルの一部はページを開いた時にはてなから読み込みます。「B!」ははてなブックマーク数で、ページを開いた時点の件数を表示しています（ブラウザで開いた場合）。
  </footer>
</div>
<script>
(function () {
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.tab'));
  function select(id) {
    var found = false;
    tabs.forEach(function (t) { if (t.getAttribute('aria-controls') === id) found = true; });
    if (!found) id = tabs[0].getAttribute('aria-controls');
    tabs.forEach(function (t) {
      var on = t.getAttribute('aria-controls') === id;
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      document.getElementById(t.getAttribute('aria-controls')).hidden = !on;
    });
    try { localStorage.setItem('digestTab', id); } catch (e) {}
  }
  tabs.forEach(function (t) { t.addEventListener('click', function () { select(t.getAttribute('aria-controls')); }); });
  var saved = null;
  try { saved = localStorage.getItem('digestTab'); } catch (e) {}
  select(saved || tabs[0].getAttribute('aria-controls'));
})();
(function () {
  var rows = Array.prototype.slice.call(document.querySelectorAll('li[data-fill]'));
  rows.forEach(function (li, i) {
    var cb = '__hecb' + i;
    window[cb] = function (d) {
      if (!d) return;
      var a = li.querySelector('.title a');
      if (d.title && a.getAttribute('data-ph') === '1') { a.textContent = d.title; a.removeAttribute('data-ph'); }
      var fav = li.querySelector('.thumb.fav');
      if (d.screenshot && fav && !/noimage/.test(d.screenshot)) {
        var img = new Image();
        img.onload = function () { img.className = 'thumb'; img.alt = ''; fav.replaceWith(img); };
        img.src = d.screenshot;
      }
    };
    var s = document.createElement('script');
    s.src = 'https://b.hatena.ne.jp/entry/jsonlite/?url=' + encodeURIComponent(li.getAttribute('data-url')) + '&callback=' + cb;
    document.body.appendChild(s);
  });
})();
(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll('a.hb[data-url]'));
  function show(a, n) {
    a.querySelector('.hb-n').textContent = n;
    a.title = 'はてなブックマーク ' + n + ' users';
    if (n === 0) a.classList.add('zero');
    a.hidden = false;
  }
  for (var i = 0; i < links.length; i += 20) {
    (function (chunk, idx) {
      var cb = '__hbcb' + idx;
      window[cb] = function (data) {
        chunk.forEach(function (a) { show(a, (data && data[a.getAttribute('data-url')]) || 0); });
      };
      var s = document.createElement('script');
      s.src = 'https://bookmark.hatenaapis.com/count/entries?' + chunk.map(function (a) { return 'url=' + encodeURIComponent(a.getAttribute('data-url')); }).join('&') + '&callback=' + cb;
      document.body.appendChild(s);
    })(links.slice(i, i + 20), i);
  }
})();
</script>
</body></html>
"""

def esc(x):
    return html.escape(x, quote=True)

def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    d = datetime.date.fromisoformat(data["date"])
    wd = "月火水木金土日"[d.weekday()]
    items = data["items"]
    seen_n = sum(1 for it in items if it.get("seen"))
    count = f"全{len(items)}件" + (f"（うち既出{seen_n}件）" if seen_n else "")
    hot = data.get("hotentry", [])
    tg = data.get("togetter", {}) or {}
    tg_rt, tg_day = tg.get("realtime", []), tg.get("daily", [])
    out = [HEAD, f"      <span>{d.year}年{d.month}月{d.day}日（{wd}）</span>\n",
           MID.replace("__COUNT__", count)]
    out.append('  <nav class="tabs" role="tablist">\n'
               f'    <button class="tab" role="tab" aria-controls="p-news" aria-selected="true">ニュース<span class="n">{len(items)}</span></button>\n')
    if hot:
        out.append(f'    <button class="tab" role="tab" aria-controls="p-hot" aria-selected="false">はてブ ホットエントリー<span class="n">{len(hot)}</span></button>\n')
    if tg_rt or tg_day:
        out.append(f'    <button class="tab" role="tab" aria-controls="p-tg" aria-selected="false">Togetter<span class="n">{len(tg_rt) + len(tg_day)}</span></button>\n')
    out.append('  </nav>\n\n  <section class="panel" id="p-news" role="tabpanel">\n  <ol class="list">\n')
    unknown = []
    for i, it in enumerate(items, 1):
        url = it["url"].strip()
        host = urlparse(url).netloc
        if host not in TAGS:
            unknown.append(url)
        cls, label = TAGS.get(host, ("impress", host))
        hb = "https://b.hatena.ne.jp/entry/s/" + re.sub(r"^https?://", "", url)
        m = re.search(r"/(\d{5,})\.html", url)
        code = THUMB.get(host)
        cls_li = ["item"] + (["seen"] if it.get("seen") else [])
        thumb = ""
        if code and m:
            aid = m.group(1)
            src = f"https://asset.watch.impress.co.jp/img/{code}/list/{aid[:-3]}/{aid[-3:]}/list.jpg"
            thumb = f'      <img class="thumb" src="{src}" alt="" loading="lazy" onerror="this.parentNode.classList.add(\'nothumb\');this.remove()">\n'
        else:
            cls_li.append("nothumb")
        li = " ".join(cls_li)
        out.append(f"""    <li class="{li}">
      <span class="index">{i:02d}</span>
{thumb}      <div class="item-body">
        <div class="labels">{'<span class="tag seen">既出</span>' if it.get("seen") else ""}<span class="tag {cls}">{esc(label)}</span><a class="hb" href="{esc(hb)}" target="_blank" rel="noopener" data-url="{esc(url)}" hidden>B!&nbsp;<span class="hb-n"></span></a></div>
        <span class="title"><a href="{esc(url)}" target="_blank" rel="noopener">{esc(it["title"])}</a></span>
        <p class="desc">{esc(it["desc"])}</p>
      </div>
    </li>
""")
    out.append('  </ol>\n  </section>\n\n')
    if hot:
        out.append('  <section class="panel" id="p-hot" role="tabpanel" hidden>\n  <ol class="list">\n')
        for i, it in enumerate(hot, 1):
            url = it["url"].strip()
            host = urlparse(url).netloc
            site = re.sub(r"^www\.", "", host)
            title = it.get("title") or url
            ph = "" if it.get("title") else ' data-ph="1"'
            img = it.get("image") or ""
            fill = "" if (it.get("title") and img) else " data-fill"
            hb = "https://b.hatena.ne.jp/entry/s/" + re.sub(r"^https?://", "", url) if url.startswith("https") else "https://b.hatena.ne.jp/entry/" + re.sub(r"^http://", "", url)
            favsrc = "https://cdn-ak2.favicon.st-hatena.com/64?url=" + quote(url, safe="")
            if img:
                thumb = f'      <img class="thumb" src="{esc(img)}" alt="" loading="lazy" onerror="this.outerHTML=\'<span class=&quot;thumb fav&quot;><img src=&quot;{esc(favsrc)}&quot; alt=&quot;&quot;></span>\'">\n'
            else:
                thumb = f'      <span class="thumb fav"><img src="{esc(favsrc)}" alt="" loading="lazy"></span>\n'
            li = "item"
            out.append(f"""    <li class="{li}" data-url="{esc(url)}"{fill}>
      <span class="index">{i:02d}</span>
{thumb}      <div class="item-body">
        <div class="labels"><span class="tag site">{esc(site)}</span><a class="hb" href="{esc(hb)}" target="_blank" rel="noopener" data-url="{esc(url)}" hidden>B!&nbsp;<span class="hb-n"></span></a></div>
        <span class="title"><a href="{esc(url)}" target="_blank" rel="noopener"{ph}>{esc(title)}</a></span>
      </div>
    </li>
""")
        out.append('  </ol>\n  </section>\n\n')
    if tg_rt or tg_day:
        out.append('  <section class="panel" id="p-tg" role="tabpanel" hidden>\n')
        for head, rows in (("リアルタイムランキング", tg_rt), ("24時間ランキング", tg_day)):
            if not rows:
                continue
            out.append(f'  <h2 class="sub-h">{head}</h2>\n  <ol class="list">\n')
            for i, it in enumerate(rows, 1):
                url = it["url"].strip()
                hb = "https://b.hatena.ne.jp/entry/s/" + re.sub(r"^https?://", "", url)
                pv = re.sub(r"[^0-9]", "", str(it.get("pv") or ""))
                pvtag = f'<span class="tag pv">{int(pv):,} pv</span>' if pv else ""
                age = f'<span class="age">{esc(it["age"])}</span>' if it.get("age") else ""
                out.append(f"""    <li class="item nothumb">
      <span class="index">{i:02d}</span>
      <div class="item-body">
        <div class="labels">{pvtag}<a class="hb" href="{esc(hb)}" target="_blank" rel="noopener" data-url="{esc(url)}" hidden>B!&nbsp;<span class="hb-n"></span></a>{age}</div>
        <span class="title"><a href="{esc(url)}" target="_blank" rel="noopener">{esc(it["title"])}</a></span>
      </div>
    </li>
""")
            out.append('  </ol>\n')
        out.append('  </section>\n\n')
    out.append(FOOT)
    fn = f"digest{d:%Y%m%d}.html"
    open(fn, "w", encoding="utf-8").write("".join(out))
    print(f"{fn}: ニュース{len(items)}件（既出{seen_n}件）・ホットエントリー{len(hot)}件・Togetter{len(tg_rt)}+{len(tg_day)}件")
    if unknown:
        print("WARNING: 未登録ドメイン（タグ追加が必要）:", *unknown, sep="\n  ")

if __name__ == "__main__":
    main()
