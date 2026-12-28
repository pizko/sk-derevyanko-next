#!/usr/bin/env python3
"""Проверка готовой сборки. python3 tests/check.py [--env production] [--dir dist]"""
import argparse, collections, hashlib, html, json, re, sys
from pathlib import Path
from urllib.parse import unquote

ap = argparse.ArgumentParser(); ap.add_argument("--env", default="preview"); ap.add_argument("--dir", default="dist"); a = ap.parse_args()
D = Path(a.dir).resolve(); err = []
pages = sorted(D.rglob("*.html")); titles, h1s, linked = collections.Counter(), collections.Counter(), set()
FOREIGN = r"916[\s\-()]*731|9167314907|Дубининск|112782417|СК-Ремонт|ск-ремонт|jtbnkfflfq"  # чужие контакты и счётчик
for f in D.rglob("*"):
    if f.suffix in {".html", ".js", ".css", ".svg", ".xml", ".txt"} and (m := re.search(FOREIGN, f.read_text(), re.I)):
        err.append(f"чужие данные {m[0]!r}: {f.relative_to(D)}")
ids = {f: set(re.findall(r'\bid="([^"]+)"', f.read_text())) for f in pages}
for f in pages:
    s, n = f.read_text(), str(f.relative_to(D))
    bad = lambda t: err.append(f"{t}: {n}")
    if s.count("<h1") != 1: bad("не один h1")
    titles[re.search("<title>(.*?)</title>", s)[1]] += 1
    h1s[re.sub("<.*?>|\\s", "", re.search("<h1.*?</h1>", s, re.S)[0])] += 1
    if not re.search(r'<meta name="description" content="[^"]{40,}', s): bad("короткое описание")
    if (n == "404.html" or a.env == "preview") != ("noindex" in s): bad("неверный noindex")
    if a.env == "production" and n != "404.html" and 'rel="canonical"' not in s: bad("нет canonical")
    if len(ids[f]) != len(re.findall(r'\bid="', s)): bad("повтор id")
    if re.search(r"Elementor|wp-content|lorem|>CTA<", s): bad("мусор старого сайта")
    if "tel:+79265886968" not in s or "Партийный" not in s: bad("нет контактов")
    for j in re.findall(r'ld\+json">(.*?)</script>', s, re.S): json.loads(j)
    for im in re.findall(r"<img[^>]*>", s):
        if "alt=" not in im: bad("img без alt")
    if n == "404.html": continue
    refs = re.findall(r'(?<![\w-])(?:href|src)="([^"]+)"', s) + [x.strip().split(" ")[0] for ss in re.findall(r'srcset="([^"]+)"', s) for x in ss.split(",")]
    for r in map(html.unescape, refs):
        if re.match(r"(https?:|tel:|mailto:|data:)", r): continue
        p, _, h = r.partition("#"); p = unquote(p.split("?")[0])
        t = (f.parent / p).resolve() if p else f
        if t.is_dir(): t /= "index.html"
        if not t.is_file(): bad(f"битая ссылка {r}"); continue
        if t != f: linked.add(t)
        if h and t in ids and h not in ids[t]: bad(f"нет якоря {r}")
err += [f"повтор title: {t}" for t, c in titles.items() if c > 1]
err += [f"страница без входящих ссылок: {f.relative_to(D)}" for f in pages if f not in linked and f.name != "404.html" and f != D / "index.html"]
for n, md5 in (("technical-plan", "c24e97b047f4e8279db4b74e007f62d8"), ("interior-3d", "017d73061253b75671f28358cea334f4")):  # оригиналы, побайтно
    if hashlib.md5((D / f"assets/animations/{n}.svg").read_bytes()).hexdigest() != md5: err.append(f"SVG изменён: {n}")
# цены: в исходниках нет вписанных руками, в сборке нет незаполненных подстановок и чужих сумм
ROOT = Path(__file__).resolve().parent.parent; PRICE = r"\d[\d \u00a0]*\d(?:\s|&nbsp;)*(?:₽|руб)|\d+\s*тыс\.?\s*(?:₽|руб)"
for f in [*(ROOT / "src/content").rglob("*.html"), *(ROOT / "src/data").glob("*.json"), ROOT / "src/build.py", ROOT / "src/scripts/site.js", ROOT / "server/llms.txt", ROOT / "server/news.php"]:
    if m := re.search(PRICE, re.sub(r"def money.*?\n\n", "", f.read_text(), flags=re.S)): err.append(f"цена вписана мимо prices.json {m[0]!r}: {f.relative_to(ROOT)}")
J = json.loads((ROOT / "src/data/prices.json").read_text()); rates = {x["price"] for x in J["design"] + J["tariffs"]}
for f in [*pages, D / "llms.txt"]:
    if not f.is_file(): continue
    s = html.unescape(f.read_text())
    if m := re.search(r"\{\{[^}]*\}\}", s): err.append(f"незаполненная подстановка {m[0]}: {f.relative_to(D)}")
    for m in re.finditer(r"(\d[\d \u00a0]*\d)[ \u00a0]₽", s):
        n = int(re.sub(r"\D", "", m[1]))
        if not any(n % r == 0 and n // r <= 300 for r in rates): err.append(f"сумма не из прайса {m[0]!r}: {f.relative_to(D)}")
print(f"{len(pages)} страниц, ошибок: {len(err)}"); print("\n".join(err[:40])); sys.exit(bool(err))
