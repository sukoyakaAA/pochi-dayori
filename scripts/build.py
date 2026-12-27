"""content/matome.json から、トップページ・まとめの各ページ・サイトマップを作る。

  python scripts/build.py

まとめを増やすときは content/matome.json に足して、このスクリプトを動かす。id が null のものは「準備中」になる。
"""
import json
from html import escape as e
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://sukoyakaaa.github.io/pochi-dayori/"
AFF = "https://hb.afl.rakuten.co.jp/hgc/5a221cfa.84952e49.5a221cfb.8fe186d1/?pc="
C = json.loads((ROOT / "content/matome.json").read_text(encoding="utf-8"))
M = C["matome"]
SRC = {n: (ROOT / "src" / n).read_text(encoding="utf-8") for n in ("style.css", "symbols.svg", "hero.html", "footer.html")}


def yen(n):
    return "1万円未満" if n > 9000 else f"{n:,}円まで"


def pic(n):
    return f'<svg aria-hidden="true"><use href="#{n}"/></svg>'


def aff(i):
    url = f"https://search.rakuten.co.jp/search/mall/{quote(i['search'], safe='')}/?max={i['max']}"
    return e(AFF + quote(url, safe=""))


def card(m, up, tag="h3"):
    t, href = ("a", f' href="{up}{m["id"]}/"') if m["id"] else ("div", "")
    go = '<span class="go">まとめを読む</span>' if m["id"] else '<span class="note">準備中</span>'
    return (f'<{t} class="c"{href} data-k="{e(m["kind"])}" data-p="{m["max"]}"><div class="p">{"".join(map(pic, m["icons"]))}</div>'
            f'<div class="t"><span class="note">{e(m["kind"])}・{yen(m["max"])}</span><{tag}>{e(m["title"])}</{tag}>{go}</div></{t}>')


def page(up, path, title, desc, body, kind="website", extra="", script=""):
    v = C.get("google_site_verification")
    ver = f'\n<meta name="google-site-verification" content="{e(v)}">' if v and not path else ""
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="only light">{ver}
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{path}">
<link rel="icon" href="{up}icon.png?v=2"><link rel="apple-touch-icon" href="{up}icon.png?v=2">
<meta property="og:type" content="{kind}"><meta property="og:site_name" content="ぽち便り">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{BASE}{path}">
<meta property="og:image" content="{BASE}icon.png?v=2"><meta name="twitter:card" content="summary">
{extra}<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Maru+Gothic:wght@500;700;900&display=swap">
<style>
{SRC["style.css"]}</style>
</head>
<body>
{SRC["symbols.svg"]}
<header><div class="w"><a class="logo" href="{up or "./"}">ぽち便り</a><span class="pr">PR：広告リンクを含みます</span></div></header>
{body}
{SRC["footer.html"]}{script}</body>
</html>
"""


def article(m):
    items = "\n".join(
        f'<article class="i">{pic(i["icon"])}<div><h2>{e(i["name"])}</h2><p class="cap">{yen(i["max"])}で探す</p></div>'
        f'<dl><dt>いいところ</dt><dd>{e(i["good"])}</dd><dt>向いている人</dt><dd>{e(i["for"])}</dd><dt>気をつける点</dt><dd>{e(i["care"])}</dd></dl>'
        f'<a class="b" target="_blank" rel="sponsored noopener" href="{aff(i)}">楽天で見る</a></article>' for i in m["items"])
    more = "\n".join(card(x, "../") for x in M if x["id"] and x["id"] != m["id"])
    body = f"""<main>
<div class="at"><div class="w"><a class="back" href="../">まとめ一覧へもどる</a>
<h1>{e(m["heading"])}</h1><p>{e(m["intro"])}</p></div></div>
<div class="rule"><div class="w"><strong>選んだ基準：</strong>{e(m["rule"])}</div></div>
<div class="w"><div class="items">
{items}
</div><p class="note" style="padding-bottom:36px">イラストはイメージです。ボタンを押すと、楽天市場の検索結果が開きます。{e(m["note"])}</p></div>
<section class="more"><div class="w"><h2>ほかのまとめ</h2><div class="cards">
{more}
</div></div></section>
</main>"""
    return page("../", m["id"] + "/", m["seo_title"], m["seo_desc"], body, "article")


def index():
    ids = [m["id"] for m in M if m["id"]]
    # 前のリンク（#new-year など）で来た人を、新しいページへ移す
    move = f"<script>{{const h=location.hash.slice(1);if({json.dumps(ids)}.includes(h))location.replace(h+'/')}}</script>\n"
    b = lambda label, v, on: f'<button type="button" data-v="{v}" aria-pressed="{str(on).lower()}">{label}</button>'
    fk = "".join(b(x, x, x == "ぜんぶ") for x in ("ぜんぶ", "おやつ", "便利グッズ"))
    fp = "".join(b(yen(x), x, x == 9999) for x in (3000, 5000, 9999))
    body = f"""<main>
{SRC["hero.html"]}<section class="list"><div class="w">
<h2 style="font-size:28px">まとめをさがす</h2>
<div class="f" id="fk" role="group" aria-label="種類">{fk}</div>
<div class="f" id="fp" role="group" aria-label="予算">{fp}</div>
<div class="cards">
{chr(10).join(card(m, "") for m in M)}
</div>
<p id="none" hidden style="margin-top:24px">この組み合わせのまとめは、まだありません。予算を上げるか、種類を「ぜんぶ」に戻してください。</p>
<p class="note" style="margin-top:20px">「準備中」のまとめは、できあがったものから順番に公開します。</p>
</div></section>
</main>"""
    script = """<script>
{
const $=i=>document.getElementById(i),s={fk:'ぜんぶ',fp:9999},cards=[...document.querySelectorAll('.c')];
const pick=id=>$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;s[id]=b.dataset.v;
 for(const x of $(id).children)x.setAttribute('aria-pressed',x===b);
 for(const c of cards)c.hidden=!((s.fk==='ぜんぶ'||c.dataset.k===s.fk)&&+c.dataset.p<=+s.fp);
 $('none').hidden=cards.some(c=>!c.hidden)});
pick('fk');pick('fp');
}
</script>
"""
    return page("", "", "ぽち便り｜おやつと便利グッズ、ぜんぶ1万円未満",
                "おやつと暮らしの便利グッズを、1万円未満だけでテーマごとにまとめています。", body, extra=move, script=script)


def main():
    (ROOT / "index.html").write_text(index(), encoding="utf-8")
    live = [m for m in M if m["id"]]
    for m in live:
        (ROOT / m["id"]).mkdir(exist_ok=True)
        (ROOT / m["id"] / "index.html").write_text(article(m), encoding="utf-8")
    urls = [("", max(m["updated"] for m in live))] + [(m["id"] + "/", m["updated"]) for m in live]
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{BASE}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n", encoding="utf-8")
    print(f"{len(live) + 1}ページを作りました")


if __name__ == "__main__":
    main()
