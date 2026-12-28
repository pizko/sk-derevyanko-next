"""Боевая сборка на настоящем Apache+PHP (docker): новости, заявки, редиректы, закрытые файлы. python3 tests/server.py"""
import json, shutil, subprocess as sp, sys, time, urllib.parse as U
from pathlib import Path
W = Path("/tmp/skt"); shutil.rmtree(W, ignore_errors=True); W.mkdir()
shutil.copytree("dist", W / "public_html"); shutil.copytree("dist-private/news-private", W / "news-private")
(W / "public_html/evil.php").write_text("<?php echo 'EVIL';"); (W / "public_html/x.sql").write_text("dump")
bad = 0
def ok(c, m):
    global bad; bad += not c; print(("ok   " if c else "FAIL ") + str(m))
def q(d):
    r = sp.run([sys.executable, "-I", "schedule.py"], cwd=W / "news-private", input=json.dumps(d).encode(), capture_output=True); return r.returncode, r.stdout.decode(), r.stderr.decode()
body = "Прямой ответ на вопрос <b> нет. " .replace("<b> ", "") * 12 + "\n## Первый вопрос?\nОтвет & детали.\n- пункт один\n- пункт два\n## Второй вопрос?\n" + "Ещё текст. " * 40 + "\n## Третий вопрос?\nИтог."
item = lambda s, k: dict(slug=s, title=f"Проверочная новость {k} о ремонте", seo_title=f"Проверка новости {k}: ремонт квартиры в Москве", seo_description="Описание проверочной новости для теста сервера. " * 3, primary_keyword=f"ключ новости {k}", summary="Короткий анонс проверочной новости, который виден под заголовком.", body=body, source="https://example.com/a", related=["/remont-kuhni-v-moskve/"])
for x in ("a", "b"):
    d = item("test-" + x, x); d["seo_description"] = d["seo_description"][:150]; d["body"] += " Вариант " + x; c, o, e = q({"action": "add", "items": [d]}); ok(c == 0, "schedule add " + e)
c, o, e = q({"action": "publish_now", "slugs": ["test-a"]}); ok(c == 0, "publish_now " + e)
c, o, e = q({"action": "add", "items": [item("bad", "c") | {"body": "<script>" + body}]}); ok(c != 0, "HTML в статье отклоняется")
sp.run(["docker", "rm", "-f", "skt"], capture_output=True)
sp.run(["docker", "run", "-d", "--name", "skt", "-p", "8099:80", "-v", f"{W}:/var/www/", "php:8.4-apache", "bash", "-c",
        "cd /; rmdir /var/www/html; mv /var/www/public_html /var/www/html; chown -R www-data /var/www; printf '#!/bin/sh\\ncat >> /var/www/mail.txt\\n' > /usr/local/bin/sm; chmod +x /usr/local/bin/sm; echo 'sendmail_path=/usr/local/bin/sm' > /usr/local/etc/php/conf.d/m.ini; a2enmod rewrite headers expires deflate; exec apache2-foreground"], check=True, stdout=sp.DEVNULL)
def get(p, *h, https=True):
    a = ["curl", "-s", "-D", "-", "http://127.0.0.1:8099" + U.quote(p, safe="/?=&%"), "-H", "Host: sk-derevyanko.ru", *sum((["-H", x] for x in h), [])] + (["-H", "X-Forwarded-Proto: https"] if https else [])
    r = sp.run(a, capture_output=True).stdout.decode(); hd, _, b = r.partition("\r\n\r\n")
    loc = next((U.unquote(l[10:]) for l in hd.split("\r\n") if l.lower().startswith("location:")), ""); return int(hd.split()[1]) if hd else 0, loc, b
for _ in range(40):
    if get("/")[0] == 200: break
    time.sleep(1)
S = "https://sk-derevyanko.ru"
if get("/")[0] != 200:
    print(get("/")[:2], sp.run("docker logs skt 2>&1 | tail -15; docker exec skt ls -la /var/www /var/www/html | head -20; curl -si -m5 -H \"Host: sk-derevyanko.ru\" -H \"X-Forwarded-Proto: https\" http://127.0.0.1:8099/ | head -20", shell=True, capture_output=True).stdout.decode()); sys.exit(1)
s, _, b = get("/"); ok(s == 200 and "104567459" in b and "noindex" not in b and "/send.php" in b, "главная: 200, Метрика, индексация, обработчик")
s, _, b = get("/новости/"); ok(s == 200 and "/news/test-a" in b and "test-b" not in b and "blog-" in b and "<!--news-->" not in b, "список: новость видна, будущая скрыта, статьи на месте")
s, _, b = get("/news/test-a"); ok(s == 200 and "TPL_" not in b and b.count("<h1") == 1 and f'canonical" href="{S}/news/test-a"' in b and "noindex" not in b and 'href="#s2"' in b and "/remont-kuhni-v-moskve/" in b and "&amp; детали" in b, "новость целиком")
json.loads(b.split('ld+json">')[1].split("</script>")[0]); Path("/tmp/skt-news.html").write_text(b)
ok(get("/news/test-b")[0] == 404, "неопубликованная новость 404"); s, _, b = get("/news/net"); ok(s == 404 and "Нет такой страницы" in b, "своя 404")
s, _, b = get("/sitemap-news.xml"); ok(s == 200 and b.count("<loc>") == 1, "sitemap-news"); ok("sitemap-news.xml" in get("/sitemap.xml")[2], "sitemap-news в общем индексе")
for a, t in {"/news": "/новости/", "/news/test-a/": "/news/test-a", "/sitemap_index.xml": "/sitemap.xml", "/page-sitemap.xml": "/sitemap.xml", "/portfolio-term/shelipha/": "/portfolio/", "/category/uncategorized/": "/новости/", "/author/todaystudio/": "/новости/", "/blog-treschiny-posle-remonta/": "/chistovaya-otdelka-kvartiry-v-moskve/", "/blog-realnye-obekty-do-dogovora/": "/portfolio/", "/kontakty": "/kontakty/", "/portfolio/новокузнецкая": "/portfolio/новокузнецкая/", "/kontakty/index.html": "/kontakty/"}.items():
    s, l, _ = get(a); ok(s == 301 and l == S + t, f"301 {a} → {l}")
import re
rules = re.findall(r"^RewriteRule \^((?:blog-|\(remont|\(otdelka|\(dizayn|\(ремонт|ремонт)[^ ]+) https://sk-derevyanko\.ru(/\S+/) \[R=301,L\]", Path("server/htaccess").read_text(), re.M); n = 0
for pat, to in rules:
    g = re.match(r"\(([^)]+)\)/\?\$", pat); names = g[1].split("|") if g else [re.sub(r"\(/\|\$\)|/\?\$", "", pat)]
    for a in names:
        n += 1
        for p in (f"/{a}/", f"/{a}"):
            s, l, _ = get(p)
            if (s, l) != (301, S + to) or get(to)[0] != 200: ok(False, f"редирект {p}: {s} {l}")
ok(n >= 73, f"редиректов одним шагом на страницу 200: {n}")
ok(get("/uslugi/", https=False)[:2] == (301, S + "/uslugi/"), "http → https")
for p, c in {"/evil.php": 404, "/news.php": 404, "/x.sql": 403, "/.htaccess": 403, "/goods/1": 410, "/wp-login.php": 404, "/portfolio/новокузнецкая/": 200, "/send.php": 405}.items(): ok(get(p)[0] == c, f"{p} {c}")
m = n = 0
for l in Path("tests/old-urls.tsv").read_text().splitlines():
    p, to = l.split("\t"); s, loc, _ = get(p)
    want = (404, "") if to == "-" else (301, S + "/" + (to if to in ("", "#about") else to + "/"))
    n += 1; m += (s, loc) != want
    if (s, loc) != want and m < 15: print("  не так:", p, s, loc, "ждали", want)
ok(not m, f"старых русских адресов проверено {n}, не туда {m}")
ok(all(get("/" + x + "/")[0] == 200 for x in {l.split("\t")[1] for l in Path("tests/old-urls.tsv").read_text().splitlines()} - {"-", "#about", ""}), "все их цели отвечают 200")
ok([get(x)[0] for x in ("/новости/", "/portfolio/шелепиха/", "/нет-такой-страницы/", "/ремонт-санузла-что-угодно-7")] == [200, 200, 404, 301], "живые русские адреса целы, чужие 404")
def post(d, o=S):
    r = sp.run(["curl", "-s", "-w", "%{http_code}", "http://127.0.0.1:8099/send.php", "-H", "Host: sk-derevyanko.ru", "-H", "X-Forwarded-Proto: https", "-H", "Origin: " + o, "-H", "Content-Type: application/json", "-d", json.dumps(d)], capture_output=True).stdout.decode(); return int(r[-3:])
L = {"name": "Тест\r\nBcc: x@y.z", "phone": "+7 (916) 123-45-67", "interest": "60 м²", "utm_source": "yandex"}
ok(post(L, "https://evil.ru") == 403, "чужой сайт не отправит заявку"); ok(post({"phone": "12"}) == 422, "короткий телефон"); ok(post(L) == 200, "заявка принята")
import base64; m = sp.run(["docker", "exec", "skt", "cat", "/var/www/mail.txt"], capture_output=True).stdout.decode(); t = base64.b64decode(m.replace("\r", "").split("\n\n", 1)[1]).decode()
ok("To: info@sk-derevyanko.ru" in m and "Bcc" not in m and "Телефон: +7 (916) 123-45-67" in t and "utm_source: yandex" in t, "письмо с данными, адрес info@")
ok([post(L) for _ in range(5)][-1] == 429, "защита от потока заявок")
sp.run(["docker", "logs", "skt"]) if bad else None
sp.run(["docker", "rm", "-f", "skt"], capture_output=True); print("ОШИБОК:", bad); sys.exit(bool(bad))
