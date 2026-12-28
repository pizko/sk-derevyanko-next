#!/usr/bin/env python3
"""Сборка сайта СК Деревянко. Только стандартная библиотека Python.
  python3 src/build.py                      превью: noindex, без sitemap, форма в тестовом режиме
  python3 src/build.py --env production     боевая сборка в dist/ (индексация, canonical, sitemap)
"""
import argparse, datetime, hashlib, html, json, posixpath, re, shutil
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent.parent
SRC, PUB = ROOT / "src", ROOT / "public"
ap = argparse.ArgumentParser()
ap.add_argument("--env", choices=["preview", "production"], default="preview")
ap.add_argument("--out", default=str(ROOT / "dist"))
ap.add_argument("--base", default="", help="базовый путь для 404.html, например /sk-derevyanko-next/")
ap.add_argument("--lead-endpoint", default=None, help="адрес обработчика заявок; пусто = тестовый режим")
A = ap.parse_args()
OUT, PROD = Path(A.out), A.env == "production"
if A.lead_endpoint is None:
    A.lead_endpoint = "/send.php" if PROD else ""
PRIV = OUT.parent / (OUT.name + "-private")  # кладётся рядом с папкой сайта, снаружи не видна

data = lambda n: json.loads((SRC / "data" / f"{n}.json").read_text())
CO, PR, PROJ, SVC, IMG = (data(n) for n in ("company", "prices", "projects", "services", "images"))
TEL, TEL2 = ("tel:+" + re.sub(r"\D", "", CO[k]) for k in ("phone", "phone2"))
esc = lambda s: html.escape(str(s), quote=True)
rub = lambda n: f"{n:,}".replace(",", "\u00a0") + "\u00a0₽"
nb = lambda s: re.sub(r"(?<![\w-])(в|и|с|к|на|по|от|до|за|из|о|у|для|под|без|или|не) ", "\\1\u00a0", s, flags=re.I)


RATE = {x["id"]: x["price"] for x in PR["design"] + PR["tariffs"]}


def money(t):
    """{{standard}} → 35 000 ₽, {{standard*60}} → 2 100 000 ₽, {{date}} → 28 декабря 2026. Все ставки в src/data/prices.json."""
    t = re.sub(r"\{\{(" + "|".join(RATE) + r")(?:\*(\d+))?\}\}", lambda m: rub(RATE[m[1]] * int(m[2] or 1)), t)
    return t.replace("{{date}}", ru(PR["as_of"]))


MONTH = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
ru = lambda d: f"{int(d[8:10])} {MONTH[int(d[5:7]) - 1]} {d[:4]}"


def load(folder):
    res = {}
    for f in sorted((SRC / "content" / folder).glob("*.html")):
        m = re.match(r"<!--(.*?)-->\n", (t := money(f.read_text())), re.S)
        res[f.stem] = {**json.loads(m[1]), "body": t[m.end():], "slug": f.stem}
    return res


PAGES, ARTS = load("pages"), load("articles")
if not PROD:  # черновики видны только в превью
    PAGES |= load("drafts")
ARTS = dict(sorted(ARTS.items(), key=lambda x: x[1]["date"], reverse=True))
GROUP = {p: g for g in SVC for p in g["pages"]}
PRICES = "/ceny-na-remont-kvartir-v-moskve/"
BLOG = "/новости/"
ADDR = CO["street"].replace("корп. ", "корп.\u00a0").replace("стр. ", "стр.\u00a0")
SITE = []  # (путь, раздел) для sitemap


class Page:
    """Хранит глубину страницы, чтобы ссылки были относительными: работает и в корне домена, и в папке GitHub Pages."""

    def __init__(self, path, absolute=False):
        self.path, self.absolute = path, absolute

    def u(self, target):
        if re.match(r"^(https?:|mailto:|tel:|#)", target):
            return target
        p, _, h = target.partition("#")
        h = "#" + h if h else ""
        if self.absolute:
            return (A.base or "/") + quote(p.lstrip("/")) + h
        if p == self.path and h:
            return h
        rel = posixpath.relpath(p, self.path)
        if p.endswith("/") and not rel.endswith("/"):
            rel += "/"
        return quote(rel) + h


def pic(P, name, alt, sizes="(max-width:760px) 100vw, 50vw", eager=False, mask=True, cls=""):
    w, h = IMG[name]
    big = w if w < 1280 else 1280
    b = P.u(f"/assets/img/{name}")
    ss = lambda e: f"{b}-640.{e} 640w, {b}-1280.{e} {big}w"
    load_ = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    return (f'<picture class="{"mask " if mask else ""}{cls}"><source type="image/avif" srcset="{ss("avif")}" sizes="{sizes}">'
            f'<img src="{b}-640.webp" srcset="{ss("webp")}" sizes="{sizes}" width="{w}" height="{h}" alt="{esc(alt)}" {load_}></picture>')


def lead_link(P, text, type_="", cls="btn mag", arrow="→"):
    return (f'<a class="{cls}" href="{P.u("/kontakty/#form")}" data-lead data-type="{esc(type_)}">{text} <span>{arrow}</span></a>')


ARR = {"→": "M3 12h17M14 6l6 6-6 6", "←": "M21 12H4M10 6l-6 6 6 6", "↓": "M12 3v17M6 14l6 6 6-6"}


def arrows(doc):
    """Стрелки рисуем SVG: в кириллических наборах шрифтов их нет, и на разных устройствах символ выглядел бы по-разному."""
    return re.sub(r">([→←↓])<", lambda m: f'><svg class="ar" viewBox="0 0 24 24" aria-hidden="true"><path d="{ARR[m[1]]}"/></svg><', doc)


def lines(*ls):
    return "".join(f'<span class="ln{" ind" if l.startswith(">") else ""}"><span>{l.lstrip(">")}</span></span> ' for l in ls)


# ───────────────────────── общие части

NAV = [("Проекты", "/portfolio/"), ("Услуги", "/uslugi/"), ("Цены", PRICES), ("О компании", "/#about"), ("Как работаем", "/#process"), ("Новости", "/новости/"), ("Контакты", "/kontakty/")]


def header(P):
    items = ""
    for name, href in NAV:
        cur = ' aria-current="page"' if P.path == href or (href == "/uslugi/" and P.path.strip("/") in GROUP) or (href == "/portfolio/" and P.path.startswith("/portfolio/")) else ""
        if href == "/uslugi/":
            cols = "".join(
                f'<div><a class="mega-h" href="{P.u("/uslugi/#" + g["id"])}">{g["name"]}</a>'
                + "".join(f'<a href="{P.u("/" + s + "/")}">{short(s)}</a>' for s in g["pages"][:4]) + "</div>" for g in SVC)
            items += (f'<div class="has-mega"><a href="{P.u(href)}"{cur}>{name}</a><button class="mega-t" type="button" aria-expanded="false" aria-controls="mega" aria-label="Показать разделы услуг"><i></i></button>'
                      f'<div class="mega" id="mega"><div class="mega-in">{cols}</div></div></div>')
        else:
            items += f'<a href="{P.u(href)}"{cur}>{name}</a>'
    menu = "".join(f'<a href="{P.u(h)}">{n}</a>' for n, h in NAV)
    return f'''<a class="skip" href="#main">Перейти к содержимому</a>
<header class="hdr" id="hdr"><div class="hdr-in">
<a class="logo" href="{P.u("/")}" aria-label="СК Деревянко, на главную"><img src="{P.u("/assets/img/emblem.webp")}" width="52" height="52" alt=""><b>СК&nbsp;Деревянко</b></a>
<nav class="nav" aria-label="Основное меню">{items}</nav>
<a class="hdr-tel" href="{TEL}">{CO["phone"]}</a>
<a class="btn btn-s mag hdr-cta" href="{P.u("/#calc")}">Рассчитать стоимость</a>
<a class="hdr-call" href="{TEL}" aria-label="Позвонить {CO["phone"]}"></a>
<button class="burger" type="button" aria-label="Меню" aria-expanded="false" aria-controls="menu"><i></i><i></i></button>
</div></header>
<div class="menu" id="menu" hidden><nav aria-label="Мобильное меню">{menu}</nav>
<div class="menu-foot"><a class="menu-tel" href="{TEL}">{CO["phone"]}</a><a href="{TEL2}">{CO["phone2"]}</a><a href="{CO["telegram_chat"]}" rel="noopener">Telegram</a><a href="{CO["whatsapp"]}" rel="noopener">WhatsApp</a></div></div>'''


def short(slug):
    t = PAGES[slug]["h1"]
    return re.sub(r"\s+в Москве$", "", t)


def footer(P):
    dirs = "".join(f'<a href="{P.u("/uslugi/#" + g["id"])}">{g["name"]}</a>' for g in SVC)
    return f'''<footer class="ftr"><p class="ftr-word" aria-hidden="true">Деревянко</p>
<div class="ftr-grid">
<div><h2>Связаться</h2><p><a class="ftr-tel" href="{TEL}">{CO["phone"]}</a><a class="ftr-tel" href="{TEL2}">{CO["phone2"]}</a><a href="mailto:{CO["email"]}">{CO["email"]}</a></p></div>
<div><h2>Адрес</h2><p>{CO["postal"]}, {CO["city"]},<br>{ADDR}<a href="{CO["maps"]}" rel="noopener">Открыть в Яндекс Картах</a></p></div>
<div><h2>Услуги</h2><p>{dirs}</p></div>
<div><h2>Компания</h2><p><a href="{P.u("/portfolio/")}">Проекты</a><a href="{P.u(PRICES)}">Цены</a><a href="{P.u(BLOG)}">Новости и статьи</a><a href="{P.u("/kontakty/")}">Контакты</a></p>
<p class="ftr-soc"><a href="{CO["telegram_channel"]}" rel="noopener">Telegram-канал</a><a href="{CO["vk"]}" rel="noopener">ВКонтакте</a><a href="{CO["youtube"]}" rel="noopener">YouTube</a><a href="{CO["dzen"]}" rel="noopener">Дзен</a></p></div>
</div>
<div class="ftr-bot"><span>© {datetime.date.today().year} {CO["legal"]}</span><a href="{P.u("/privacy-policy/")}">Политика обработки персональных данных</a></div></footer>
<div class="m-bar"><a class="m-call" href="{TEL}">Позвонить</a><a class="m-lead" href="{P.u("/#calc")}">Рассчитать стоимость</a></div>
{modal(P)}
<div class="lb" hidden role="dialog" aria-modal="true" aria-label="Просмотр фото"><button class="lb-x" type="button">Закрыть</button><button class="lb-p" type="button" aria-label="Предыдущее фото">←</button><figure><img alt=""><figcaption aria-live="polite"></figcaption></figure><button class="lb-n" type="button" aria-label="Следующее фото">→</button></div>
<div class="cursor" aria-hidden="true">Фото</div>'''


def form(P, src, full=False):
    types = ""
    if full:
        opts = "".join(f'<label><input type="radio" name="object" value="{o}"{" checked" if not i else ""}><span>{o}</span></label>' for i, o in enumerate(["Квартира", "Дом", "Офис", "Коммерческое помещение", "Другое"]))
        types = f'<fieldset class="fld types"><legend>Тип объекта</legend><div>{opts}</div></fieldset><label class="fld"><span>Площадь, м²</span><input name="area" inputmode="numeric" maxlength="6"></label><label class="fld"><span>Комментарий</span><input name="comment" maxlength="400"></label>'
    return f'''<form class="lead" novalidate data-src="{src}" data-endpoint="{esc(A.lead_endpoint)}">
<input class="hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
<label class="fld"><span>Имя</span><input name="name" autocomplete="name" maxlength="80"></label>
<label class="fld"><span>Телефон</span><input name="phone" type="tel" inputmode="tel" autocomplete="tel" required placeholder="+7 (___) ___-__-__" maxlength="18" aria-describedby="e-{src}"></label>
{types}<input type="hidden" name="interest">
<label class="agree"><input type="checkbox" name="agree" required aria-describedby="e-{src}"><span>Согласен на обработку персональных данных по <a href="{P.u("/privacy-policy/")}" target="_blank">политике</a></span></label>
<div class="form-act"><button class="btn" type="submit">Отправить заявку</button></div>
<p class="form-msg" id="e-{src}" role="alert"></p></form>'''


def modal(P):
    return f'''<dialog class="lm" id="lead-modal" aria-labelledby="lm-h"><div class="lm-in"><button class="lm-x" type="button">Закрыть</button>
<h2 id="lm-h">Обсудить ремонт</h2><p class="lm-sub">Перезвоним, ответим на вопросы и договоримся о бесплатном замере.</p><p class="lm-ctx" hidden></p>
{form(P, "modal")}
<p class="lm-alt">Быстрее по телефону: <a href="{TEL}">{CO["phone"]}</a></p></div></dialog>'''


# ───────────────────────── блоки

def design_block(P):
    cards = ""
    for i, d in enumerate(PR["design"], 1):
        cards += f'''<article class="box rv"><div class="sk-service-art"><img data-anim="{d["art"]}" src="{P.u(f"/assets/animations/{d['art']}.svg")}" width="540" height="360" alt="{"План кухни-гостиной: чертёж собирается по частям" if i == 1 else "Объёмная модель кухни-гостиной: интерьер собирается по частям"}"></div>
<p class="num">0{i}</p><h3>{d["name"]}</h3><p>{d["text"]}</p><p class="price">от {rub(d["price"])}<small>/м²</small></p><div class="box-act">{lead_link(P, "Обсудить", d["name"], "lnk")}<a class="lnk quiet" href="{P.u(d["path"])}">Что входит</a></div></article>'''
    return f'<div class="svc-design">{cards}</div><p class="anim-ctl"><button type="button" class="anim-t" aria-pressed="false" hidden>Остановить анимацию</button></p>'


def tariffs_block(P, head="h3"):
    c = ""
    for i, t in enumerate(PR["tariffs"], 1):
        rows = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in t["rows"])
        c += f'<article class="box tariff rv"><p class="num">0{i}</p><h3>{t["name"]}</h3><dl>{rows}</dl><p class="price">от {rub(t["price"])}<small>/м²</small></p><a class="lnk" href="#calc" data-tariff="{t["id"]}">Рассчитать <span>→</span></a></article>'
    return f'<{head} class="svc-sub rv">Ремонт под ключ: три тарифа</{head}><div class="svc-tariffs">{c}</div><p class="svc-foot rv">Цены на {ru(PR["as_of"])}. Тариф — это стоимость работ, материалы считаются отдельно. Точную смету готовим бесплатно за 3 рабочих дня по вашему проекту, погрешность 5–10%.</p>'


def calc_block(P):
    tar = "".join(f'<label><input type="radio" name="c-tariff" value="{t["id"]}" data-price="{t["price"]}"{" checked" if not i else ""}><span>{t["name"]}<small>от {rub(t["price"])}/м²</small></span></label>' for i, t in enumerate(PR["tariffs"]))
    obj = "".join(f'<label><input type="radio" name="c-object" value="{o}"{" checked" if not i else ""}><span>{o}</span></label>' for i, o in enumerate(["Новостройка", "Вторичка", "Дом", "Коммерческое"]))
    des = "".join(f'<label><input type="radio" name="c-design" value="{v}" data-price="{p}"{" checked" if v == "tech" else ""}><span>{n}<small>{s}</small></span></label>' for v, p, n, s in [
        ("tech", 0, "Технический", "в подарок к ремонту"), ("full", PR["design"][1]["price"], "Полный с 3D", f'от {rub(PR["design"][1]["price"])}/м²'), ("own", 0, "Есть свой", "работаем по нему")])
    base = 60 * PR["tariffs"][0]["price"]
    return f'''<section class="sec calc" id="calc" aria-labelledby="calc-h">
<div class="calc-head"><h2 class="mid" id="calc-h">Посчитайте<br>свой ремонт</h2><p class="rv">Сумма видна сразу, телефон оставлять не нужно.</p></div>
<form class="calc-ui" onsubmit="return false">
<fieldset class="types"><legend>Что ремонтируем</legend><div>{obj}</div></fieldset>
<div class="calc-area"><label for="c-area">Площадь</label><output for="c-area"><b>60</b> м²</output><input id="c-area" type="range" min="20" max="250" step="1" value="60"></div>
<fieldset class="types big"><legend>Тариф</legend><div>{tar}</div></fieldset>
<fieldset class="types big"><legend>Дизайн-проект</legend><div>{des}</div></fieldset></form>
<div class="calc-out" aria-live="polite"><p class="calc-cap">Работы и дизайн-проект</p><p class="calc-sum">от <b>{rub(base)}</b></p>
<dl><div><dt>Работы</dt><dd data-o="works">от {rub(base)}</dd></div><div><dt>Дизайн-проект</dt><dd data-o="design">в подарок</dd></div><div><dt>Материалы</dt><dd>отдельно, по смете</dd></div></dl>
<p class="calc-note">Это нижняя граница по тарифу. Итог зависит от состояния объекта, демонтажа и планировки, его называем после бесплатного замера.</p>
{lead_link(P, "Получить подробную смету", "Расчёт с калькулятора", "btn mag calc-go")}</div></section>'''


def project_card(P, p, sizes="(max-width:760px) 100vw, 33vw"):
    n = sum(1 for k in IMG if k.startswith(f"pf/{p['slug']}-"))
    return f'''<article class="card rv" data-view><a class="card-open" href="{P.u(p["path"])}" data-gallery="{p["slug"]}" data-count="{n}" data-name="{esc(p["name"])}" aria-label="{esc(p["name"])}: смотреть {n} фото">{pic(P, p["cover"], p["h1"] + ", Москва", sizes)}</a>
<div class="card-meta"><h3><a href="{P.u(p["path"])}">{p["name"]}</a></h3><p>{p["type"]}, {n} фото</p><a class="lnk" href="{P.u(p["path"])}">Подробнее о проекте <span>→</span></a></div></article>'''


FAQ = [
    ("Сколько стоит ремонт?", f"Минимальная стоимость работ — от {rub(RATE['standard'])} за квадратный метр по тарифу «Стандарт», «Дизайнерский» — от {rub(RATE['designer'])}, «Индивидуальный» — от {rub(RATE['individual'])}. Точная сумма зависит от сложности проекта: её даёт смета после бесплатного замера."),
    ("Материалы входят в цену?", "Нет, тариф — это стоимость работ. Материалы считаются отдельно: можно закупать самим или поручить закупку нам. Наценка согласуется заранее, перед покупкой вы утверждаете счёт, а доставку мы фиксируем фотоотчётом."),
    ("Какие сроки ремонта?", "Обычно от двух месяцев до полугода, в зависимости от площади и объёма работ. Точный срок фиксируем в договоре."),
    ("Как происходит оплата?", "Оплата делится на этапы, каждый прописан в договоре. Перед началом этапа вносится предоплата, так вы контролируете весь процесс."),
    ("Можно ли работать по проекту другого дизайнера?", "Да. Работаем по вашему дизайн-проекту или разрабатываем новый."),
    ("Можно посмотреть другие объекты?", "Да. Позвоните, и мы договоримся о встрече на одном из текущих объектов: покажем стройку как есть."),
    ("Как контролировать ремонт из другого города?", "Каждую неделю присылаем фото и видео с объекта и остаёмся на связи. Опыт работы с удалёнными заказчиками у нас есть. Технадзор тоже можно пригласить в любой момент."),
    ("Есть ли гарантия?", "Да, 3 года с момента сдачи объекта. Если за это время проявятся дефекты, устраним их бесплатно. Обязательства прописаны в договоре."),
]


def faq_html(items):
    return "".join(f"<details><summary>{q}<i></i></summary><p>{nb(a)}</p></details>" for q, a in items)


def faq_ld(items):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<.*?>", "", a)}} for q, a in items]}


def form_section(P):
    return f'''<section class="sec form-sec" id="form" aria-labelledby="form-h"><div class="form-head"><h2 class="mid" id="form-h">Обсудить проект</h2><p>Перезвоним, ответим на вопросы и договоримся о бесплатном замере.</p>
<ul class="form-alt"><li><a href="{TEL}">{CO["phone"]}</a></li><li><a href="{CO["telegram_chat"]}" rel="noopener">Написать в Telegram</a></li><li><a href="{CO["whatsapp"]}" rel="noopener">Написать в WhatsApp</a></li></ul></div>{form(P, "full", True)}</section>'''


def cta_band(P, text="Посчитаем ваш объект", type_=""):
    return f'''<section class="band"><p class="mid">{text}</p><div><a class="cta-tel" href="{TEL}">{CO["phone"]}</a>{lead_link(P, "Получить расчёт", type_)}</div></section>'''


# ───────────────────────── каркас

ORG = {"@type": ["HomeAndConstructionBusiness", "GeneralContractor"], "@id": CO["domain"] + "/#org", "name": CO["name"], "legalName": CO["legal"], "url": CO["domain"] + "/",
       "image": CO["domain"] + "/assets/img/og.jpg", "logo": CO["domain"] + "/assets/img/icon-180.png", "telephone": [TEL[4:], TEL2[4:]], "email": CO["email"], "priceRange": f"от {rub(RATE['standard'])}/м²",
       "founder": {"@type": "Person", "name": CO["founder"]}, "address": {"@type": "PostalAddress", "streetAddress": CO["street"], "addressLocality": CO["city"], "postalCode": CO["postal"], "addressCountry": "RU"},
       "areaServed": [{"@type": "City", "name": "Москва"}, {"@type": "AdministrativeArea", "name": "Московская область"}], "hasMap": CO["maps"],
       "sameAs": [CO[k] for k in ("maps", "telegram_channel", "vk", "youtube", "dzen")]}
OFFERS = {"@type": "OfferCatalog", "name": "Услуги и цены", "itemListElement": [
    {"@type": "Offer", "itemOffered": {"@type": "Service", "name": x["name"] if "text" in x else f"Ремонт под ключ, тариф «{x['name']}»"},
     "priceSpecification": {"@type": "UnitPriceSpecification", "minPrice": x["price"], "priceCurrency": "RUB", "unitCode": "MTK"}} for x in PR["design"] + PR["tariffs"]]}
ABS = lambda p: CO["domain"] + quote(p)
VER = hashlib.md5(b"".join(p.read_bytes() for d in ("styles", "scripts") for p in sorted((SRC / d).iterdir()))).hexdigest()[:8]


def crumbs(P, trail):
    li = "".join(f'<li><a href="{P.u(h)}">{n}</a></li>' if h else f'<li aria-current="page">{n}</li>' for n, h in trail)
    ld = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, **({"item": ABS(h)} if h else {})} for i, (n, h) in enumerate(trail, 1)]}
    return f'<nav class="crumbs" aria-label="Хлебные крошки"><ol>{li}</ol></nav>', ld


METRIKA = f'''<script>(function(m,e,t,r,i,k,a){{m[i]=m[i]||function(){{(m[i].a=m[i].a||[]).push(arguments)}};m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)}})(window,document,"script","https://mc.yandex.ru/metrika/tag.js","ym");ym({CO["metrika"]},"init",{{clickmap:true,trackLinks:true,accurateTrackBounce:true,webvisor:true}});document.addEventListener("sk:event",function(e){{if(e.detail.name!=="link_click")ym({CO["metrika"]},"reachGoal",e.detail.name)}})</script><noscript><img src="https://mc.yandex.ru/watch/{CO["metrika"]}" style="position:absolute;left:-9999px" alt=""></noscript>''' if PROD else ""
VERIFY = f'<meta name="yandex-verification" content="{CO["yandex_verification"]}"><meta name="google-site-verification" content="{CO["google_verification"]}">' if PROD else ""


def render(P, title, desc, main, ld=(), section="pages", cls="", preload="", og="article", tpl=False):
    graph = [{**ORG, **({"hasOfferCatalog": OFFERS} if P.path in ("/", PRICES) else {})}, {"@type": "WebPage", "@id": ABS(P.path) + "#page", "url": ABS(P.path), "name": title, "description": desc, "inLanguage": "ru", "about": {"@id": ORG["@id"]}}, *ld]
    seo = f'<link rel="canonical" href="{ABS(P.path)}">' if PROD and (tpl or not P.absolute) else '<meta name="robots" content="noindex, nofollow">'
    fonts = "".join(f'<link rel="preload" href="{P.u("/assets/fonts/" + f + ".woff2")}" as="font" type="font/woff2" crossorigin>' for f in ("alumni-sans-cyrillic", "manrope-cyrillic"))
    doc = f'''<!doctype html><html lang="ru" class="no-js"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">{seo}<meta name="theme-color" content="#08090A">
<meta property="og:type" content="website"><meta property="og:locale" content="ru_RU"><meta property="og:site_name" content="{CO["name"]}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{ABS(P.path)}"><meta property="og:image" content="{CO["domain"]}/assets/img/og.jpg"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{P.u("/assets/img/icon-48.png")}" type="image/png"><link rel="apple-touch-icon" href="{P.u("/assets/img/icon-180.png")}">
<script>(function(r){{r.className="js";setTimeout(function(){{window.__ready||(r.className="no-js")}},3500)}})(document.documentElement)</script>
{VERIFY if P.path == "/" else ""}{fonts}{preload}<link rel="stylesheet" href="{P.u("/assets/css/site.css")}?v={VER}">
<script type="application/ld+json">{'"TPL_LD"' if tpl else json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))}</script></head>
<body class="{cls}" data-root="{P.u("/") or "./"}">{header(P)}
<main id="main">{main}</main>
{footer(P)}
<script src="{P.u("/assets/js/site.js")}?v={VER}" defer></script>{METRIKA}</body></html>'''
    out = OUT / ("404.html" if P.absolute else P.path.strip("/") + "/index.html" if P.path != "/" else "index.html")
    if tpl:
        out = PRIV / "news-private/template.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(arrows(doc))
    if not P.absolute:
        SITE.append((P.path, section))


# ───────────────────────── страницы

def home():
    P = Page("/")
    card = {p["slug"]: p for p in PROJ}
    stm = [("eni-koridor", "s1", "0.18", "Свет и потолки"), ("eni-pol", "s2", "-0.1", "Полы"), ("prime-shkaf", "s3", "0.24", "Отделка"), ("shel-spalnya-2", "s4", "-0.16", "Интерьер")]
    figs = "".join(f'<figure class="stmt-pic {c}" data-speed="{s}">{pic(P, n, "Этап ремонта: " + t.lower(), "(max-width:600px) 33vw, 20vw")}<figcaption>{t}</figcaption></figure>' for n, c, s, t in stm)
    steps = [("Знакомство", "Оставляете заявку, перезваниваем, обсуждаем задачу и договариваемся о встрече."), ("Замер и смета", "Бесплатно выезжаем на объект и готовим расчёт за 3 рабочих дня. Погрешность сметы 5–10%."),
             ("Договор", "Фиксируем состав работ, сроки, стоимость и этапы оплаты."), ("Проект", "Работаем по вашему дизайн-проекту или разрабатываем новый."),
             ("Материалы", "Подбираем и закупаем всё необходимое у проверенных поставщиков, или вы закупаете сами."), ("Ремонт", "Выполняем работы по плану. Каждую неделю присылаем фото- и видеоотчёт с объекта."),
             ("Сдача", "Принимаем объект вместе, устраняем замечания и передаём готовое пространство.")]
    steps = "".join(f'<li class="step"><span class="step-n">0{i}</span><div><h3>{a}</h3><p>{nb(b)}</p></div></li>' for i, (a, b) in enumerate(steps, 1))
    dirs = "".join(f'<li class="rv"><a href="{P.u("/uslugi/#" + g["id"])}"><b>{g["name"]}</b><span>{g["note"]}</span><i>→</i></a></li>' for g in SVC)
    zones = "".join(f'<figure class="rv">{pic(P, n, "ЖК Прайм парк: " + t.lower(), "(max-width:760px) 100vw, 33vw")}<figcaption>{t}</figcaption></figure>' for n, t in [("prime-zerkalo", "Санузел за стеклом"), ("prime-spalnya", "Спальня"), ("prime-dush", "Душевая")])
    arts = "".join(f'<li><a href="{P.u(a["path"])}">{a["h1"]}</a></li>' for a in [ARTS[k] for k in ("blog-priemka-sanuzla-posle-remonta", "blog-snachala-elektrika-ili-steny", "blog-kogda-delayut-styazhku-pola")])
    main = f'''
<section class="hero" id="top"><div class="hero-img" data-speed="0.12">{pic(P, "shel-gostinaya", "Кухня-гостиная в квартире на Шелепихе после ремонта СК Деревянко", "(max-width:900px) 150vh, 90vw", True)}<p class="cap"><a href="{P.u(card["shelepiha"]["path"])}">Квартира на Шелепихе</a></p></div>
<h1 class="hero-h"><span class="big">{lines("Ремонт", ">квартир")}</span><span class="sub">под ключ в Москве</span></h1>
<div class="hero-foot"><p class="hero-txt">Проектируем и ремонтируем квартиры, дома и коммерческие помещения: от первых чертежей до готового интерьера.</p>
<p class="hero-price"><b>от {rub(RATE['standard'])}/м²</b><span>Работы, материалы отдельно. При ремонте под ключ технический дизайн-проект в подарок</span></p>
<div class="hero-act"><a class="btn mag" href="#calc">Рассчитать стоимость <span>→</span></a><a class="lnk" href="#projects">Смотреть проекты <span>↓</span></a></div></div></section>

<section class="sec svc draw" id="design" aria-labelledby="draw-h"><div class="sec-head"><h2 class="giant" id="draw-h">{lines("Сначала", "проект")}</h2><p class="sec-note rv">Чертёж и объёмная модель показывают ремонт до его начала.</p></div>
{design_block(P)}</section>

<section class="stmt" aria-labelledby="stmt-h">{figs}
<h2 class="giant" id="stmt-h"><span class="ln" data-drift="-1"><span>От бетона</span></span> <span class="ln ind" data-drift="1"><span>до готового</span></span> <span class="ln" data-drift="-1"><span>интерьера</span></span></h2>
<p class="stmt-txt rv">Одна команда отвечает за проектирование, инженерные работы, черновую и чистовую отделку, закупку материалов и контроль качества.</p></section>

<section class="sec prj" id="projects" aria-labelledby="prj-h"><div class="sec-head"><h2 class="giant" id="prj-h">{lines("Наши", "проекты")}</h2><p class="sec-note rv">Семь объектов в Москве. Нажмите на фото, чтобы открыть галерею.</p></div>
<div class="prj-grid">{"".join(project_card(P, card[s]) for s in ("shelepiha", "sky-house", "eniteo", "ochakovskaya", "detsky-centr", "novokuznetskaya"))}</div></section>

<section class="sec case" aria-labelledby="case-h"><div class="case-head"><h2 class="giant" id="case-h">{lines("Прайм парк")}</h2></div>
<figure class="case-main" data-view><a class="card-open" href="{P.u(card["prime-park"]["path"])}" data-gallery="prime-park" data-count="10" data-name="ЖК Прайм парк" aria-label="ЖК Прайм парк: смотреть 10 фото">{pic(P, "prime-vannaya", "Ванная в ЖК Прайм парк после ремонта", "(max-width:900px) 100vw, 66vw")}</a></figure>
<dl class="case-spec rv"><div><dt>Объект</dt><dd>Квартира</dd></div><div><dt>Где</dt><dd>Москва, ЖК Прайм парк</dd></div><div><dt>Помещения</dt><dd>Спальня, ванная, душевая, гардероб</dd></div></dl>
<p class="case-txt rv">{card["prime-park"]["text"]}</p><p class="case-row-link rv"><a class="lnk" href="{P.u(card["prime-park"]["path"])}">Все фото проекта <span>→</span></a></p>
<div class="case-row">{zones}</div></section>

<section class="sec svc" id="services" aria-labelledby="svc-h"><div class="sec-head"><h2 class="giant" id="svc-h">{lines("Наши", "услуги")}</h2><p class="sec-note rv">Ремонт под ключ. Цены за квадратный метр, <a class="lnk" href="#design">дизайн-проект отдельно</a></p></div>
{tariffs_block(P)}</section>
{calc_block(P)}

<section class="sec dirs" aria-labelledby="dirs-h"><div class="dirs-head"><h2 class="mid" id="dirs-h">Что мы<br>ремонтируем</h2><p class="rv"><a class="lnk" href="{P.u("/uslugi/")}">Все {len(GROUP)} услуг <span>→</span></a></p></div><ul class="dirs-list">{dirs}</ul></section>

<section class="sec about" id="about" aria-labelledby="about-h"><div class="about-pic"><img src="{P.u("/assets/img/sergey-derevyanko.webp")}" width="493" height="740" alt="Сергей Деревянко, основатель компании" loading="lazy" decoding="async"></div>
<div class="about-txt"><h2 class="about-h" id="about-h">За результат отвечает<br>Сергей Деревянко</h2><blockquote class="rv"><p>Я лично слежу за качеством и уверен: ремонт должен приносить радость, а не стресс.</p></blockquote>
<p class="rv">Моя миссия — освободить вас от лишних забот и подарить уютное, красивое и долговечное жильё. Для меня важно, чтобы каждая квартира, за которую мы берёмся, становилась домом, в который хочется возвращаться.</p><p class="about-sign rv">Сергей Деревянко, основатель компании</p></div></section>

<section class="sec nums" aria-label="Условия работы"><ul class="nums-list"><li class="rv"><b data-count>5+</b><span>лет занимаемся ремонтом</span></li><li class="rv"><b>7</b><span>объектов с фото в портфолио</span></li><li class="rv"><b>5–10%</b><span>погрешность сметы</span></li><li class="rv"><b data-count>3 года</b><span>гарантия по договору</span></li></ul></section>

<section class="sec hidden-w" aria-labelledby="hid-h"><figure class="rv">{pic(P, "sky-kollektor", "Коллекторный шкаф водоснабжения в ЖК Скай Хаус", "(max-width:900px) 100vw, 45vw")}<figcaption>Коллекторный шкаф, ЖК Скай Хаус</figcaption></figure>
<div><h2 class="mid" id="hid-h">Красивое начинается с того, чего не видно</h2><ul class="checks"><li class="rv"><h3>Приёмка скрытых работ</h3><p>Электрику, трубы и гидроизоляцию проверяем до того, как их закроет отделка.</p></li><li class="rv"><h3>Отчёт каждую неделю</h3><p>Фото и видео с объекта: видно, что сделано и какие материалы завезены.</p></li><li class="rv"><h3>Открыты для технадзора</h3><p>Готовы к любым проверкам и покажем текущий объект до подписания договора.</p></li></ul>
<h3 class="reads-h">Как проверить подрядчика самому</h3><ul class="reads">{arts}</ul></div></section>

<section class="sec proc" id="process" aria-labelledby="proc-h"><div class="proc-head"><h2 class="giant" id="proc-h">{lines("Как мы", "работаем")}</h2><p class="sec-note rv">Семь этапов, от первого звонка до ключей.</p></div><ol class="steps">{steps}</ol></section>

<section class="sec reviews" id="reviews" aria-labelledby="rev-h"><div><h2 class="mid" id="rev-h">Отзывы на Яндекс Картах</h2><p class="rv">Отзывы и оценка загружаются прямо из карточки компании, мы их не редактируем.</p><p class="rv"><a class="lnk" href="{CO["maps"]}" rel="noopener">Открыть карточку <span>→</span></a></p></div>
<div class="rev-w"><iframe src="{CO["reviews_widget"]}" title="Отзывы о СК Деревянко на Яндекс Картах" loading="lazy"></iframe></div></section>

<section class="sec faq" aria-labelledby="faq-h"><div class="faq-head"><h2 class="mid" id="faq-h">Частые вопросы</h2></div><div class="faq-list">{faq_html(FAQ)}</div></section>

<section class="cta" id="contacts" aria-labelledby="cta-h"><h2 class="giant cta-h" id="cta-h"><span class="ln" data-drift="-1"><span>Есть</span></span> <span class="ln ind" data-drift="1"><span>объект?</span></span></h2>
<div class="cta-side"><p class="rv">Расскажите о помещении, подготовим предварительную оценку стоимости.</p><a class="cta-tel rv" href="{TEL}">{CO["phone"]}</a><p class="cta-addr rv">{CO["city"]}, {ADDR}<br><a href="mailto:{CO["email"]}">{CO["email"]}</a></p></div></section>
{form_section(P)}'''
    render(P, "Ремонт квартир в Москве под ключ | СК Деревянко", f"Ремонт квартир, домов и коммерческих помещений в Москве под ключ: от {rub(RATE['standard'])}/м², смета с погрешностью 5–10%, еженедельные фотоотчёты, гарантия 3 года.", main,
           [{"@type": "WebSite", "@id": CO["domain"] + "/#site", "url": CO["domain"] + "/", "name": CO["name"], "inLanguage": "ru"}, faq_ld(FAQ)], cls="home")


def prose(P, body):
    """Ссылки → относительные, таблицы → складываются на телефоне, вопросы → раскрывающиеся блоки, h2/h3 → оглавление."""
    faqs, toc = [], []
    body = re.sub(r"\{\{pic:([^|]+)\|([^|]+)\|([^}]+)\}\}", lambda m: f'<figure>{pic(P, m[1], m[2], "(max-width:900px) 100vw, 55vw")}<figcaption>{m[3]}</figcaption></figure>', body)
    body = re.sub(r'href="(/[^"]*)"', lambda m: f'href="{P.u(unquote(html.unescape(m[1])))}"', body)

    def table(m):
        t = m[0]
        heads = [re.sub("<.*?>", "", x).strip() for x in re.findall(r"<th>(.*?)</th>", t, re.S)]
        if "<thead" not in t and heads:
            t = re.sub(r"(<table>\s*(?:<tbody>\s*)?)(<tr>.*?</tr>)", lambda k: "<table><thead>" + k[2] + "</thead><tbody>" , t, count=1, flags=re.S)
            t = t if "</tbody>" in t else t.replace("</table>", "</tbody></table>")
        def row(r):
            i = iter(range(99))
            return re.sub(r"<td>", lambda _: f'<td data-l="{esc(heads[k]) if (k := next(i)) < len(heads) else ""}">', r[0])
        return '<div class="tbl">' + re.sub(r"<tr>.*?</tr>", row, t, flags=re.S) + "</div>"
    body = re.sub(r"<table>.*?</table>", table, body, flags=re.S)

    def faq(m):
        head, rest = "Частые вопросы", m[2]
        items = re.findall(r"<p>\s*<strong>(.*?)</strong>\s*(?:<br\s*/?>)?\s*(.*?)</p>", rest, re.S) or re.findall(r"<h3>(.*?)</h3>\s*((?:<p>.*?</p>\s*)+)", rest, re.S)
        if not items:
            return m[0]
        items = [(q.strip(), re.sub(r"^<p>|</p>\s*$", "", a.strip())) for q, a in items]
        faqs.extend(items)
        tail = re.sub(r"<p>\s*<strong>.*?</p>", "", rest, flags=re.S) if "<h3>" not in rest else re.sub(r"<h3>.*?</h3>\s*(?:<p>.*?</p>\s*)+", "", rest, flags=re.S)
        return f"<h2>{head}</h2><div class=\"faq-in\">{faq_html(items)}</div>{tail}"
    body = re.sub(r"<h[23]>(Частые вопросы|FAQ|Часто спрашивают)</h[23]>(.*?)(?=<h2>|<h3>Смотрите также|\Z)", faq, body, flags=re.S)

    n = iter(range(1, 99))
    top = "h2" if len(re.findall("<h2>", body)) > 3 else "h[23]"
    def head(m):
        i = next(n)
        toc.append((f"s{i}", re.sub("<.*?>", "", m[2])))
        return f'<{m[1]} id="s{i}">{m[2]}</{m[1]}>'
    body = re.sub(rf"<({top})>(.*?)</\1>", head, body, flags=re.S)
    return body, toc, faqs


def toc_html(toc):
    return '<nav class="toc" aria-label="На странице"><p>На странице</p>' + "".join(f'<a href="#{i}">{t}</a>' for i, t in toc) + "</nav>" if len(toc) > 2 else ""


def inner_hero(P, trail, h1, lead, img, alt, cap="", type_="", price=""):
    c, ld = crumbs(P, trail)
    long_ = " long" if len(h1) > 34 else ""
    return f'''<section class="ihero">{c}<div class="ih-t"><h1 class="{long_.strip()}">{h1}</h1>{f'<p class="ih-lead">{nb(lead)}</p>' if lead else ""}{price}<div class="hero-act">{lead_link(P, "Обсудить объект", type_ or h1)}<a class="ih-tel" href="{TEL}">{CO["phone"]}</a></div></div>
<figure class="ih-p">{pic(P, img, alt, "(max-width:900px) 100vw, 46vw", True)}{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure></section>''', ld


PREFIX = {"shel": "Шелепиха", "prime": "ЖК Прайм парк", "sky": "ЖК Скай Хаус", "eni": "ЖК Энитео", "ochak": "Большая Очаковская 2", "novok": "Новокузнецкая", "ochakovskaya": "Большая Очаковская 2", "eniteo": "ЖК Энитео", "detsky": "Детский центр"}
where = lambda n: PREFIX[n.split("/")[-1].split("-")[0]]
SPECIAL = {"remont-kuhni-v-moskve": "sky-kuhnya", "remont-kuhni-gostinoy-v-kvartire": "shel-gostinaya", "remont-vannoy-komnaty-pod-klyuch": "prime-vannaya", "remont-sanuzla-v-moskve": "novok-vannaya", "remont-tualeta-pod-klyuch": "pf/sky-house-14",
           "remont-spalni-v-kvartire": "shel-spalnya", "remont-detskoy-komnaty": "detsky-karta", "remont-koridora-i-prihozhey-v-kvartire": "shel-koridor", "remont-balkona-i-lodzhii": "pf/sky-house-04", "remont-v-stile-neoklassika": "pf/ochakovskaya-06",
           "remont-v-stile-loft": "sky-kuhnya", "remont-v-stile-minimalizm": "eni-komnata", "remont-v-skandinavskom-stile": "shel-spalnya-2", "remont-detskogo-centra-v-moskve": "detsky-holl", "remont-uchebnogo-klassa-v-moskve": "pf/detsky-centr-03",
           "remont-salonov-krasoty-v-moskve": "prime-zerkalo", "remont-salona-manikyura-v-moskve": "prime-shkaf",
           "remont-restoranov-v-moskve": "sky-kuhnya", "remont-kafe-v-moskve": "shel-stolovaya", "remont-kofeyni-v-moskve": "shel-stolovaya",
           "remont-stomatologiy-v-moskve": "detsky-holl", "remont-medicinskogo-kabineta-v-moskve": "detsky-holl", 
           "remont-resepshenov-v-ofise-v-moskve": "pf/detsky-centr-12", "elitnyy-remont-kvartir-v-moskve": "prime-zerkalo", "chernovoy-remont-kvartiry-v-moskve": "sky-kollektor"}


def related(P, slug, g):
    ps = g["pages"]
    i = ps.index(slug)
    near = [ps[(i + k) % len(ps)] for k in range(1, min(7, len(ps)))]
    return f'<section class="sec rel"><h2 class="mid">Похожие услуги</h2><ul class="links">' + "".join(f'<li><a href="{P.u("/" + s + "/")}">{short(s)}</a></li>' for s in near) + f'</ul><p><a class="lnk" href="{P.u("/uslugi/")}">Все услуги <span>→</span></a></p></section>'


def rel_projects(P, slugs):
    c = {p["slug"]: p for p in PROJ}
    return f'<section class="sec prj"><div class="rel-head"><h2 class="mid">Наши работы</h2><a class="lnk" href="{P.u("/portfolio/")}">Все проекты <span>→</span></a></div><div class="prj-grid">{"".join(project_card(P, c[s]) for s in slugs)}</div></section>'


def service(slug):
    d, g = PAGES[slug], GROUP[slug]
    P = Page(d["path"])
    img = SPECIAL.get(slug) or g["pics"][g["pages"].index(slug) % len(g["pics"])]
    home_ = g["id"] in ("kvartiry", "komnaty", "novostroyki", "serii")
    price = f'<p class="ih-price">Работы от {rub(RATE['standard'])}/м²</p>' if home_ and "₽" not in d["lead"] else ""
    hero, bl = inner_hero(P, [("Главная", "/"), ("Услуги", "/uslugi/"), (short(slug), None)], d["h1"], d["lead"], img, f"{where(img)}: объект СК Деревянко", f"Наш объект: {where(img)}", d["h1"], price)
    body, toc, faqs = prose(P, d["body"])
    top = g["id"] == "dizayn" and "stile" not in slug
    design = f'<section class="sec svc"><h2 class="mid">{"Два варианта проекта" if top else "Сначала проект, потом ремонт"}</h2>{design_block(P)}</section>'
    ld = [bl, {"@type": "Service", "name": d["h1"], "description": d["description"], "provider": {"@id": ORG["@id"]}, "areaServed": "Москва", "url": ABS(d["path"])}] + ([faq_ld(faqs)] if faqs else [])
    main = f'{hero}{design if top else ""}<section class="sec text">{toc_html(toc)}<article class="prose">{body}</article></section>{"" if top else design}{cta_band(P, type_=d["h1"])}{rel_projects(P, g["projects"])}{related(P, slug, g)}'
    render(P, d["title"], d["description"], main, ld, "services", "inner")


def prices():
    d = PAGES["ceny-na-remont-kvartir-v-moskve"]
    P = Page(d["path"])
    hero, bl = inner_hero(P, [("Главная", "/"), ("Цены", None)], d["h1"], d["lead"], "ochak-tv", "Гостиная на Большой Очаковской после ремонта", "Наш объект: Большая Очаковская 2")
    body, toc, faqs = prose(P, d["body"])
    main = f'{hero}<section class="sec svc" id="services">{tariffs_block(P, "h2")}</section>{calc_block(P)}<section class="sec svc"><h2 class="mid">Дизайн-проект</h2>{design_block(P)}</section><section class="sec text">{toc_html(toc)}<article class="prose">{body}</article></section>{cta_band(P)}'
    render(P, d["title"], d["description"], main, [bl] + ([faq_ld(faqs)] if faqs else []), "services", "inner")
    d = PAGES["skolko-stoit-remont-kvartiry-pod-klyuch-v-moskve"]
    P = Page(d["path"])
    hero, bl = inner_hero(P, [("Главная", "/"), ("Цены", PRICES), ("Сколько стоит ремонт", None)], d["h1"], "Из чего складывается смета, почему цена за метр — только ориентир и что спросить у подрядчика.", "sky-gostinaya", "Гостиная в ЖК Скай Хаус после ремонта", "Наш объект: ЖК Скай Хаус")
    body, toc, faqs = prose(P, d["body"])
    render(P, d["title"], d["description"], f'{hero}{calc_block(P)}<section class="sec text">{toc_html(toc)}<article class="prose">{body}</article></section>{cta_band(P)}{rel_projects(P, SVC[0]["projects"])}', [bl] + ([faq_ld(faqs)] if faqs else []), "services", "inner")


def catalog():
    P = Page("/uslugi/")
    c, bl = crumbs(P, [("Главная", "/"), ("Услуги", None)])
    jump = "".join(f'<a href="#{g["id"]}">{g["name"]}</a>' for g in SVC)
    secs = "".join(f'''<section class="cat" id="{g["id"]}"><div class="cat-h"><h2 class="mid">{g["name"]}</h2><p>{g["note"]}</p>{pic(P, g["pics"][0], where(g["pics"][0]) + ": объект СК Деревянко", "(max-width:900px) 100vw, 30vw")}</div><ul class="links">{"".join(f'<li><a href="{P.u("/" + s + "/")}">{short(s)}</a></li>' for s in g["pages"])}</ul></section>''' for g in SVC)
    render(P, "Услуги: ремонт квартир, домов, офисов и дизайн интерьера в Москве | СК Деревянко", f"Все услуги СК Деревянко в Москве: ремонт квартир, новостроек, офисов, магазинов и кафе, дизайн-проекты. {len(GROUP)} направлений с составом работ и примерами смет.",
           f'<section class="phead">{c}<h1 class="giant">Услуги</h1><nav class="jump" aria-label="Разделы услуг">{jump}</nav></section>{secs}{cta_band(P)}', [bl], "services", "inner")


def portfolio():
    P = Page("/portfolio/")
    c, bl = crumbs(P, [("Главная", "/"), ("Проекты", None)])
    render(P, "Портфолио: ремонт квартир и помещений в Москве, фото | СК Деревянко", "Выполненные объекты СК Деревянко в Москве: Прайм парк, Скай Хаус, Энитео, Шелепиха, Очаковская, Новокузнецкая и детский центр. Реальные фото после ремонта.",
           f'<section class="phead">{c}<h1 class="giant">Проекты</h1><p class="ih-lead">Семь объектов в Москве. Фотографии сделаны после ремонта, без визуализаций.</p></section><section class="sec prj tight"><div class="prj-grid">{"".join(project_card(P, p) for p in PROJ)}</div></section>{cta_band(P)}', [bl], "projects", "inner")
    for i, p in enumerate(PROJ):
        P = Page(p["path"])
        c, bl = crumbs(P, [("Главная", "/"), ("Проекты", "/portfolio/"), (p["name"], None)])
        ph = sorted(k for k in IMG if k.startswith(f"pf/{p['slug']}-"))
        grid = "".join(f'<a class="pv-ph" href="{P.u(f"/assets/img/{k}-1280.webp")}" data-view data-ph data-alt="{esc(p["name"])}, фото {j}">{pic(P, k, f"{p['h1']}: фото {j}", "(max-width:900px) 50vw, 33vw", j < 3, False)}</a>' for j, k in enumerate(ph, 1))
        nx = PROJ[(i + 1) % len(PROJ)]
        sv = ["remont-detskogo-centra-v-moskve", "remont-chastnogo-detskogo-sada-v-moskve", "otdelka-kommercheskih-pomesheniy-v-moskve"] if p["type"] != "Квартира" else ["remont-kvartir-pod-klyuch-v-moskve", "dizaynerskiy-remont-kvartir-v-moskve", "remont-vannoy-komnaty-pod-klyuch", "dizayn-proekt-kvartiry-v-moskve"]
        main = f'''<section class="phead pr-head">{c}<h1 class="giant">{p["name"]}</h1><dl class="pv-meta"><div><dt>Где</dt><dd>Москва</dd></div><div><dt>Объект</dt><dd>{p["type"]}</dd></div><div><dt>Помещения</dt><dd>{p["rooms"]}</dd></div></dl><p class="ih-lead">{nb(p["text"])}</p></section>
<section class="gal" aria-label="Фотографии объекта"><div class="pv-grid">{grid}</div></section>
{cta_band(P, "Рассчитать похожий проект", "Похожий проект: " + p["name"])}
<section class="sec rel"><h2 class="mid">Похожие услуги</h2><ul class="links">{"".join(f'<li><a href="{P.u("/" + s + "/")}">{short(s)}</a></li>' for s in sv)}</ul></section>
<a class="pv-next" href="{P.u(nx["path"])}"><span>Следующий проект</span><b>{nx["name"]} <em>→</em></b></a>'''
        render(P, f'{p["h1"]}, Москва: {len(ph)} фото | СК Деревянко', f'{p["h1"]} в Москве. {p["text"]}'[:200].rsplit(" ", 1)[0].rstrip(",.") + ".", main,
               [bl, {"@type": "ImageGallery", "name": p["h1"], "url": ABS(p["path"]), "image": [CO["domain"] + f"/assets/img/{k}-1280.webp" for k in ph]}], "projects", "inner")


A_TOPICS = [("elektri", ["remont-kvartir-pod-klyuch-v-moskve", "chernovoy-remont-kvartiry-v-moskve"]), ("sanuzl|santehnik", ["remont-sanuzla-v-moskve", "remont-vannoy-komnaty-pod-klyuch"]), ("kuhn", ["remont-kuhni-v-moskve", "remont-kuhni-gostinoy-v-kvartire"]),
            ("chernov|styazhk|skryt", ["chernovoy-remont-kvartiry-v-moskve", "kapitalnyy-remont-kvartir-v-moskve"]), ("chistov|sten|pola|defekt|tresch", ["chistovaya-otdelka-kvartiry-v-moskve", "remont-kvartir-pod-klyuch-v-moskve"]),
            ("arend", ["remont-kvartiry-dlya-sdachi-v-arendu", "nedorogoy-remont-kvartiry-v-moskve"]), ("40-m2", ["remont-odnokomnatnyh-kvartir-v-moskve", "remont-kvartiry-studii-pod-klyuch-v-moskve"]), ("55-m2", ["remont-dvuhkomnatnyh-kvartir-v-moskve", "remont-evrodvushki-i-evrotreshki"]), ("70-m2", ["remont-trehkomnatnyh-kvartir-v-moskve", "remont-dvuhkomnatnyh-kvartir-v-moskve"]),
            ("planirovk", ["remont-kvartiry-s-pereplanirovkoy-v-moskve", "dizayn-proekt-kvartiry-v-moskve"]), ("avtorsk", ["avtorskiy-nadzor", "dizaynerskiy-remont-kvartir-v-moskve"]), ("", ["remont-kvartir-pod-klyuch-v-moskve", "ceny-na-remont-kvartir-v-moskve"])]


def articles():
    P = Page(BLOG)
    c, bl = crumbs(P, [("Главная", "/"), ("Новости", None)])
    li = "".join(f'<li><a href="{P.u(a["path"])}"><time datetime="{a["date"]}">{ru(a["date"])}</time><b>{a["h1"]}</b></a></li>' for a in ARTS.values())
    render(P, "Новости и статьи о ремонте квартир в Москве | СК Деревянко", "Как выбрать подрядчика, принять этапы ремонта и не переплатить за переделки. Статьи СК Деревянко для владельцев квартир в Москве.",
           f'<section class="phead">{c}<h1 class="giant">Новости</h1><p class="ih-lead">Что меняется в ремонте, как проверять этапы, выбирать материалы и принимать готовый ремонт.</p></section><section class="sec tight"><ul class="a-list"><!--news-->{li}</ul></section>{cta_band(P)}', [bl], "articles", "inner")
    keys = list(ARTS)
    for i, k in enumerate(keys):
        a = ARTS[k]
        P = Page(a["path"])
        c, bl = crumbs(P, [("Главная", "/"), ("Новости", BLOG), (a["h1"], None)])
        body, toc, faqs = prose(P, a["body"])
        sv = next(v for r, v in A_TOPICS if re.search(r, k))
        links = "".join(f'<li><a href="{P.u("/" + s + "/")}">{short(s)}</a></li>' for s in sv)
        more = "".join(f'<li><a href="{P.u(ARTS[x]["path"])}">{ARTS[x]["h1"]}</a></li>' for x in (keys[i + 1:] + keys[:i])[:3])
        main = f'''<section class="phead art-head">{c}<h1 class="mid">{a["h1"]}</h1><p class="a-meta"><time datetime="{a["date"]}">{ru(a["date"])}</time>{", обновлено " + ru(a["modified"]) if a.get("modified") else ""}</p></section>
<section class="sec text tight">{toc_html(toc)}<article class="prose">{body}</article></section>{cta_band(P, type_="Статья: " + a["h1"])}
<section class="sec rel two"><div><h2 class="mid">Услуги по теме</h2><ul class="links one">{links}</ul></div><div><h2 class="mid">Читать дальше</h2><ul class="links one">{more}</ul></div></section>'''
        render(P, a["title"], a["description"], main, [bl, {"@type": "Article", "headline": a["h1"], "datePublished": a["date"], "dateModified": a.get("modified", a["date"]), "author": {"@id": ORG["@id"]}, "publisher": {"@id": ORG["@id"]}, "image": CO["domain"] + "/assets/img/og.jpg", "mainEntityOfPage": ABS(a["path"])}] + ([faq_ld(faqs)] if faqs else []), "articles", "inner")


def news_template():
    """Страница новости: site.js и стили те же, подстановки TPL_* заполняет server/news.php."""
    P = Page("/news/TPL_SLUG", absolute=True)
    c = f'<nav class="crumbs" aria-label="Хлебные крошки"><ol><li><a href="/">Главная</a></li><li><a href="{P.u(BLOG)}">Новости</a></li><li aria-current="page">TPL_H1</li></ol></nav>'
    render(P, "TPL_TITLE", "TPL_DESC", f'''<section class="phead art-head">{c}<h1 class="mid">TPL_H1</h1><p class="a-meta">TPL_DATE</p><p class="ih-lead">TPL_LEAD</p></section>
<section class="sec text tight">TPL_TOC<article class="prose">TPL_BODY</article></section>{cta_band(P, type_="Новость: TPL_H1")}
<section class="sec rel"><h2 class="mid">По теме</h2><ul class="links one">TPL_REL</ul><p><a class="lnk" href="{P.u(BLOG)}">Все новости <span>→</span></a></p></section>''', cls="inner", tpl=True)


def simple():
    d = PAGES["kontakty"]
    P = Page(d["path"])
    c, bl = crumbs(P, [("Главная", "/"), ("Контакты", None)])
    body, toc, faqs = prose(P, d["body"][d["body"].index("<h2>Где мы работаем"):])
    main = f'''<section class="phead">{c}<h1 class="giant">Контакты</h1><div class="cts"><div><h2>Телефоны</h2><a class="cta-tel" href="{TEL}">{CO["phone"]}</a><a class="cta-tel" href="{TEL2}">{CO["phone2"]}</a></div>
<div><h2>Написать</h2><p><a href="{CO["telegram_chat"]}" rel="noopener">Telegram</a><a href="{CO["whatsapp"]}" rel="noopener">WhatsApp</a><a href="mailto:{CO["email"]}">{CO["email"]}</a></p></div>
<div><h2>Адрес</h2><p>{CO["postal"]}, {CO["city"]},<br>{ADDR}<a href="{CO["maps"]}" rel="noopener">Открыть в Яндекс Картах</a></p></div></div></section>{form_section(P)}
<section class="sec text">{toc_html(toc)}<article class="prose">{body}</article></section>'''
    render(P, d["title"], d["description"], main, [bl] + ([faq_ld(faqs)] if faqs else []), cls="inner")
    d = PAGES["privacy-policy"]
    P = Page(d["path"])
    c, bl = crumbs(P, [("Главная", "/"), ("Политика", None)])
    body, toc, _ = prose(P, d["body"])
    render(P, d["title"], d["description"], f'<section class="phead art-head">{c}<h1 class="mid">{d["h1"]}</h1></section><section class="sec text tight">{toc_html(toc)}<article class="prose">{body}</article></section>', [bl], cls="inner")
    P = Page("/404/", absolute=True)
    render(P, "Страница не найдена | СК Деревянко", "Такой страницы нет. Перейдите к услугам, проектам или позвоните нам.", f'<section class="phead nf"><h1 class="giant">Нет такой страницы</h1><p class="ih-lead">Возможно, адрес изменился. Начните с услуг или проектов, а если ищете что-то конкретное, позвоните: <a href="{TEL}">{CO["phone"]}</a>.</p><div class="hero-act"><a class="btn" href="{P.u("/uslugi/")}">Услуги</a><a class="lnk" href="{P.u("/portfolio/")}">Проекты</a><a class="lnk" href="{P.u("/")}">Главная</a></div></section>', cls="inner")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(PUB, OUT)
    (OUT / "assets/css").mkdir(); (OUT / "assets/js").mkdir()
    css = "\n".join((SRC / "styles" / f).read_text() for f in ("fonts.css", "base.css", "site.css"))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    (OUT / "assets/css/site.css").write_text(re.sub(r"\n\s*", "\n", css))
    shutil.copy(SRC / "scripts/site.js", OUT / "assets/js/site.js")
    home(); prices(); catalog(); portfolio(); articles(); simple()
    if PROD:
        shutil.rmtree(PRIV, ignore_errors=True)
        shutil.copytree(ROOT / "server/news-private", PRIV / "news-private")
        news_template()
        for a, b in (("htaccess", ".htaccess"), ("send.php", "send.php"), ("news.php", "news.php"), ("llms.txt", "llms.txt")):
            shutil.copy(ROOT / "server" / a, OUT / b)
        (OUT / "llms.txt").write_text(money((OUT / "llms.txt").read_text()))
    for s in GROUP:
        service(s)
    (OUT / ".nojekyll").touch()
    robots = "User-agent: *\nAllow: /\n"
    if PROD:
        for sec in ("pages", "services", "projects", "articles"):
            (OUT / f"sitemap-{sec}.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{ABS(p)}</loc></url>" for p, s in SITE if s == sec and p != "/privacy-policy/") + "</urlset>\n")
        (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f'<sitemap><loc>{CO["domain"]}/sitemap-{s}.xml</loc></sitemap>' for s in ("pages", "services", "projects", "articles", "news")) + "</sitemapindex>\n")
        robots += f'\nSitemap: {CO["domain"]}/sitemap.xml\n'
    (OUT / "robots.txt").write_text(robots)
    print(f"{A.env}: {len(SITE)} страниц → {OUT}")


if __name__ == "__main__":
    main()
