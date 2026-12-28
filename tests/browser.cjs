/* Проверки в браузере: node tests/browser.cjs URL  (нужны playwright-core и CHROME=путь к Chromium) */
const { chromium } = require(process.env.PW || "playwright-core");
const PRJ = require("../src/data/prices.json"), rate = (i) => [...PRJ.design, ...PRJ.tariffs].find((x) => x.id === i).price;
const B = process.argv[2]; let bad = 0; const ok = (c, m) => { if (!c) bad++; console.log((c ? "ok   " : "FAIL ") + m); };
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME, args: ["--no-sandbox"] });
  const P = ["", "uslugi/", "portfolio/", "portfolio/жк-скай-хаус/", "ceny-na-remont-kvartir-v-moskve/", "remont-ofisov-pod-klyuch-v-moskve/", "remont-chetyrehkomnatnyh-kvartir-v-moskve/", "remont-kvartir-serii-p-44-v-moskve/", "dizayn-proekt-ofisa/", "remont-detskogo-centra-v-moskve/", "3d-vizualizaciya-interera/", "новости/", "blog-kogda-delayut-styazhku-pola/", "blog-snachala-elektrika-ili-steny/", "kontakty/", "privacy-policy/", "404.html"];
  const errs = [];
  for (const w of [320, 360, 390, 430, 768, 1024, 1181, 1280, 1440, 1920, 2560]) {
    const p = await b.newPage({ viewport: { width: w, height: w < 800 ? 740 : 900 } });
    p.on("pageerror", (e) => errs.push(w + " " + e.message)); p.on("response", (r) => { if (r.status() >= 400 && r.url().startsWith(B)) errs.push(r.status() + " " + r.url()); });
    const out = [];
    for (const x of P) {
      await p.goto(B + x, { waitUntil: "load" }); await p.evaluate(() => document.fonts.ready);
      const r = await p.evaluate(() => { document.body.style.overflowX = "visible"; const W = document.documentElement.clientWidth;
        const cut = [...document.querySelectorAll("h1,h2,h3,p,a,li,dd,button,td,b,output,label,summary")].filter((e) => { const c = e.getBoundingClientRect(); return c.width && !e.closest("[hidden],.mega,dialog:not([open]),.skip,.stmt,.cta-h,[aria-hidden]") && (c.right > W + 1 || c.left < -1); }).slice(0, 3).map((e) => e.tagName + "." + e.className + ":" + e.textContent.trim().slice(0, 25));
        return { over: document.documentElement.scrollWidth - W, cut }; });
      if (r.over > 0 || r.cut.length) out.push(x + " " + JSON.stringify(r));
    }
    ok(!out.length, `ширина ${w}: нет переполнения ${out.join(" | ")}`); await p.close();
  }
  ok(!errs.length, "нет ошибок JS и 404 " + errs.slice(0, 5).join(" | "));

  const p = await b.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await p.goto(B); await p.waitForTimeout(500);
  const btn = await p.locator(".hero-act .btn").boundingBox(); ok(btn.y + btn.height < 844, `390×844: кнопка на первом экране (${Math.round(btn.y + btn.height)})`);
  for (const h of [568, 667, 740]) { await p.setViewportSize({ width: h < 600 ? 320 : 375, height: h }); await p.waitForTimeout(150); const q = await p.locator(".hero-act .btn").boundingBox(); ok(q.y + q.height <= h, `высота ${h}: кнопка на первом экране (${Math.round(q.y + q.height)})`); }
  await p.setViewportSize({ width: 390, height: 844 });
  await p.click(".burger"); ok(await p.isVisible("#menu"), "меню открылось"); await p.keyboard.press("Escape"); ok(!(await p.isVisible("#menu")) && await p.evaluate(() => document.activeElement.className === "burger"), "меню закрылось по Escape, фокус вернулся");
  await p.locator("#c-area").fill("100"); await p.locator('[name=c-tariff][value=designer]').check({ force: true }); await p.locator('[name=c-design][value=full]').check({ force: true }); await p.waitForTimeout(700);
  ok((await p.textContent(".calc-sum")).replace(/\s/g, "") === `от${100 * (rate("designer") + rate("full"))}₽`, "калькулятор: 100 м² по ставкам из prices.json = " + await p.textContent(".calc-sum"));
  await p.click(".calc-go"); ok(await p.isVisible("#lead-modal") && /100 м², тариф «Дизайнерский»/.test(await p.textContent(".lm-ctx")), "расчёт передан в заявку");
  const f = p.locator("#lead-modal .lead"); await f.locator("[type=submit]").click(); ok(/номер/.test(await f.locator(".form-msg").textContent()), "пустой телефон не проходит");
  await f.locator("[name=phone]").pressSequentially("89161234567"); ok(await f.locator("[name=phone]").inputValue() === "+7 (916) 123-45-67", "маска телефона: " + await f.locator("[name=phone]").inputValue());
  await f.locator("[type=submit]").click(); ok(/согласие/.test(await f.locator(".form-msg").textContent()), "без согласия не проходит");
  const posts = []; p.on("request", (r) => { if (r.method() === "POST" && r.url().startsWith(new URL(B).origin)) posts.push(r.url()); });
  await f.locator("[name=agree]").check(); await f.locator("[type=submit]").click(); ok(/не отправлена/.test(await p.textContent("#lead-modal")) && !posts.length, "тестовый режим: заявка никуда не ушла, это сказано прямо");
  ok(decodeURIComponent(await p.getAttribute("#lead-modal .lead-done .btn", "href")).includes("тариф «Дизайнерский»"), "данные подставлены в WhatsApp");
  await p.keyboard.press("Escape"); ok(!(await p.isVisible("#lead-modal")), "окно закрылось");
  await p.locator(".card-open").first().click(); await p.waitForTimeout(500); ok(/фото 1 из 9/.test(await p.textContent(".lb figcaption")), "галерея открылась");
  await p.keyboard.press("ArrowRight"); await p.waitForTimeout(600); ok(/фото 2 из 9/.test(await p.textContent(".lb figcaption")) && await p.evaluate(() => document.querySelector(".lb img").naturalWidth > 600), "галерея листается, фото загружено");
  await p.keyboard.press("Escape"); ok(!(await p.isVisible(".lb")) && await p.evaluate(() => document.body.style.overflow === ""), "галерея закрылась, прокрутка вернулась");
  await p.close();

  for (const w of [390, 1440]) {  // два полных цикла: кадры начала, сборки и собранного состояния должны различаться
    const q = await b.newPage({ viewport: { width: w, height: 900 } }); await q.goto(B); await q.locator(".svc-design").scrollIntoViewIfNeeded(); await q.waitForTimeout(300);
    for (const i of [0, 1]) { const el = q.locator(".sk-service-art img").nth(i); await el.scrollIntoViewIfNeeded(); await q.waitForTimeout(1200); const s = []; for (let t = 0; t < 9; t++) { s.push((await el.screenshot()).length); await q.waitForTimeout(2700); } ok(Math.max(...s) > Math.min(...s) * 1.25, `SVG ${i + 1} на ${w}: анимируется два цикла, размеры кадров ${s.join(" ")}`); }
    if (w === 1440) { await q.click(".anim-t"); await q.waitForTimeout(600); const el = q.locator(".sk-service-art img").nth(1), x = await el.screenshot(); await q.waitForTimeout(2500); ok(x.equals(await el.screenshot()), "кнопка останавливает анимацию на собранном кадре"); 
      await q.hover(".has-mega"); await q.waitForTimeout(700); ok(await q.isVisible(".mega"), "меню услуг открывается наведением"); }
    await q.close();
  }
  const c = await b.newContext({ reducedMotion: "reduce" }), r = await c.newPage(); await r.goto(B); ok(await r.evaluate(() => [...document.querySelectorAll(".rv")].every((e) => getComputedStyle(e).opacity === "1")), "reduced motion: всё содержимое видно");
  const n = await (await b.newContext({ javaScriptEnabled: false })).newPage(); await n.goto(B); ok(await n.locator(".prj-grid .card h3").first().isVisible(), "без JavaScript страница читается");
  console.log(bad ? `ОШИБОК: ${bad}` : "ВСЁ ПРОШЛО"); await b.close(); process.exit(bad ? 1 : 0);
})().catch((e) => { console.log(String(e).slice(0, 900)); process.exit(1); });
