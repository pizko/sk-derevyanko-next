/* СК Деревянко. Анимации, меню, галерея, калькулятор, заявки. Без библиотек.
   Механика появления, дрейфа строк и параллакса перенесена из исходного дизайна. */
(() => {
  const d = document, body = d.body, $ = (s, r = d) => r.querySelector(s), $$ = (s, r = d) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const emit = (name, detail = {}) => d.dispatchEvent(new CustomEvent("sk:event", { detail: { name, ...detail } }));  // точка подключения Метрики, без персональных данных

  /* блокировка прокрутки без скачка ширины */
  let locks = 0;
  const lock = (on) => {
    locks = Math.max(0, locks + (on ? 1 : -1));
    if (on && locks === 1) { body.style.paddingRight = innerWidth - d.documentElement.clientWidth + "px"; body.style.overflow = "hidden"; }
    if (!locks) { body.style.overflow = body.style.paddingRight = ""; }
  };

  /* появление: строки заголовков, блоки, фото через маску */
  let pending = $$(".rv, .giant, .hero-h, .mask");
  if (reduce) { pending.forEach((t) => t.classList.add("in")); pending = []; }
  const onReveal = () => {
    const line = innerHeight * 0.94;
    const hit = pending.filter((t) => t.getBoundingClientRect().top < line);
    if (!hit.length) return;
    pending = pending.filter((t) => !hit.includes(t));
    hit.forEach((t) => t.classList.add("in"));
  };

  const hdr = $("#hdr"), mega = $(".has-mega"), megaT = $(".mega-t");
  let lastY = scrollY;
  const onHeader = () => {
    const y = scrollY;
    hdr.classList.toggle("solid", y > 40 || mega.classList.contains("open"));
    hdr.classList.toggle("hide", y > 600 && y > lastY && !mega.classList.contains("open") && !hdr.contains(d.activeElement));
    lastY = y;
  };

  const par = $$("[data-speed]"), drift = $$("[data-drift]");
  const onMotion = () => {
    if (reduce) return;
    const vh = innerHeight;
    par.forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.bottom < -200 || r.top > vh + 200) return;
      if (el.classList.contains("hero-img")) { el.style.transform = `translate3d(0,${(scrollY * 0.12).toFixed(1)}px,0)`; return; }
      const k = parseFloat(el.dataset.speed) * (innerWidth < 600 ? 0 : 1);
      el.style.transform = `translate3d(0, ${((r.top + r.height / 2 - vh / 2) * -k).toFixed(1)}px, 0)`;
    });
    drift.forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.bottom < 0 || r.top > vh) return;
      el.style.transform = `translate3d(${(((r.top + r.height / 2 - vh / 2) / vh) * (innerWidth < 600 ? 14 : 60) * el.dataset.drift).toFixed(1)}px, 0, 0)`;
    });
  };

  const steps = $$(".step"), tocL = $$(".toc a"), tocH = tocL.map((a) => d.getElementById(a.hash.slice(1)));
  const current = (els, at) => { let c = -1; els.forEach((s, i) => { if (s && s.getBoundingClientRect().top < at) c = i; }); return c; };
  const onSteps = () => {
    if (steps.length) { const c = current(steps, innerHeight * 0.55); steps.forEach((s, i) => s.classList.toggle("act", i === c)); }
    if (tocL.length) { const c = current(tocH, 160); tocL.forEach((a, i) => a.classList.toggle("on", i === c)); }
  };

  const bar = $(".m-bar"), barHide = [$(".hero-act .btn"), $("#calc"), $("#form")].filter(Boolean);
  const inView = (el) => { const r = el.getBoundingClientRect(); return r.top < innerHeight - 40 && r.bottom > 0; };
  const onBar = () => bar.classList.toggle("off", barHide.some(inView));

  let tick = false;
  const frame = () => { onReveal(); onHeader(); onMotion(); onSteps(); onBar(); tick = false; };
  addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(frame); } }, { passive: true });
  addEventListener("resize", frame);
  frame();

  /* меню услуг на десктопе */
  let megaTimer;
  const setMega = (on) => { clearTimeout(megaTimer); mega.classList.toggle("open", on); megaT.setAttribute("aria-expanded", on); onHeader(); };
  megaT.addEventListener("click", () => setMega(megaT.getAttribute("aria-expanded") !== "true"));
  if (fine) {
    mega.addEventListener("pointerenter", () => { megaTimer = setTimeout(() => setMega(true), 120); });
    mega.addEventListener("pointerleave", () => { clearTimeout(megaTimer); megaTimer = setTimeout(() => setMega(false), 220); });
  }
  mega.addEventListener("focusout", (e) => { if (e.relatedTarget && !mega.contains(e.relatedTarget)) setMega(false); });
  mega.addEventListener("click", (e) => { if (e.target.closest(".mega a")) setMega(false); });
  d.addEventListener("click", (e) => { if (!mega.contains(e.target)) setMega(false); });

  /* мобильное меню */
  const burger = $(".burger"), menu = $("#menu"), mainEls = [$("#main"), $(".ftr"), bar];
  const setMenu = (open) => {
    if (open !== menu.hidden) return;
    burger.setAttribute("aria-expanded", open); menu.hidden = !open; body.classList.toggle("menu-open", open);
    mainEls.forEach((e) => { e.inert = open; }); lock(open);
    if (open) hdr.classList.remove("hide");
  };
  burger.addEventListener("click", () => setMenu(menu.hidden));
  menu.addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });
  matchMedia("(min-width:1181px)").addEventListener("change", (e) => { if (e.matches) setMenu(false); });

  /* счётчики */
  if (!reduce) $$("[data-count]").filter((el) => el.closest(".nums-list")).forEach((el) => {
    const m = el.textContent.match(/^(\d+)(.*)$/), to = +m[1];
    new IntersectionObserver(([x], io) => {
      if (!x.isIntersecting) return;
      io.disconnect();
      const t0 = performance.now();
      const step = (t) => { const k = Math.max(0, Math.min(1, (t - t0) / 1400)); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))) + m[2]; if (k < 1) requestAnimationFrame(step); };
      requestAnimationFrame(step);
    }, { threshold: 0.3 }).observe(el);
  });

  /* магнитные кнопки и курсор на фото: только мышь */
  if (fine && !reduce) {
    $$(".mag").forEach((b) => {
      b.addEventListener("pointermove", (e) => { const r = b.getBoundingClientRect(); b.style.transform = `translate(${(e.clientX - r.left - r.width / 2) * 0.12}px, ${(e.clientY - r.top - r.height / 2) * 0.2}px)`; });
      b.addEventListener("pointerleave", () => { b.style.transform = ""; });
    });
    const cur = $(".cursor");
    addEventListener("pointermove", (e) => { cur.style.left = e.clientX + "px"; cur.style.top = e.clientY + "px"; cur.classList.toggle("on", !!e.target.closest(".card-open, .pv-ph")); }, { passive: true });
  } else $(".cursor").remove();

  /* фирменные SVG: стартуют с начала цикла, когда блок виден; можно остановить на собранном кадре */
  const anims = $$("img[data-anim]"), animT = $(".anim-t");
  if (anims.length && !reduce) {
    const src = anims.map((i) => i.getAttribute("src"));
    const still = (on) => anims.forEach((im, i) => { im.src = on ? src[i].replace(".svg", "-still.svg") : src[i]; });
    animT.hidden = false;
    animT.addEventListener("click", () => {
      const on = animT.getAttribute("aria-pressed") !== "true";
      animT.setAttribute("aria-pressed", on); animT.textContent = on ? "Запустить анимацию" : "Остановить анимацию"; still(on);
    });
  }

  /* просмотр фото */
  const lb = $(".lb"), lbImg = $("img", lb), lbCap = $("figcaption", lb), root = new URL(body.dataset.root, location.href);
  let list = [], idx = 0, opener = null;
  const show = (i) => {
    idx = (i + list.length) % list.length;
    lb.classList.add("load"); lbImg.onload = lbImg.onerror = () => lb.classList.remove("load");
    lbImg.src = list[idx].s; lbImg.alt = list[idx].a; lbCap.textContent = `${list[idx].a} из ${list.length}`;
    new Image().src = list[(idx + 1) % list.length].s;
  };
  const openLb = (items, i, from) => { list = items; opener = from; lb.hidden = false; lock(true); [hdr, ...mainEls].forEach((e) => { e.inert = true; }); show(i); $(".lb-x", lb).focus(); emit("project_gallery_open"); };
  const closeLb = () => { if (lb.hidden) return; lb.hidden = true; [hdr, ...mainEls].forEach((e) => { e.inert = false; }); lock(false); opener && opener.focus({ preventScroll: true }); };
  const plain = (e) => !(e.metaKey || e.ctrlKey || e.shiftKey || e.button);
  $$("[data-gallery]").forEach((a) => a.addEventListener("click", (e) => {
    if (!plain(e)) return;
    e.preventDefault();
    const { gallery, count, name } = a.dataset;
    openLb(Array.from({ length: +count }, (_, i) => ({ s: new URL(`assets/img/pf/${gallery}-${String(i + 1).padStart(2, "0")}-1280.webp`, root).href, a: `${name}, фото ${i + 1}` })), 0, a);
  }));
  const phs = $$("[data-ph]");
  phs.forEach((a, i) => a.addEventListener("click", (e) => { if (plain(e)) { e.preventDefault(); openLb(phs.map((x) => ({ s: x.href, a: x.dataset.alt })), i, a); } }));
  $(".lb-x", lb).addEventListener("click", closeLb);
  $(".lb-p", lb).addEventListener("click", () => show(idx - 1));
  $(".lb-n", lb).addEventListener("click", () => show(idx + 1));
  lb.addEventListener("click", (e) => { if (e.target === lb || e.target.tagName === "FIGURE") closeLb(); });
  lb.addEventListener("keydown", (e) => {   // Tab ходит только внутри окна
    if (e.key !== "Tab") return;
    const f = $$("button", lb), i = f.indexOf(d.activeElement); e.preventDefault(); f[(i + (e.shiftKey ? f.length - 1 : 1)) % f.length].focus();
  });
  let tx = null, ty = 0;
  lb.addEventListener("touchstart", (e) => { tx = e.touches.length === 1 ? e.touches[0].clientX : null; ty = e.touches[0].clientY; }, { passive: true });
  lb.addEventListener("touchend", (e) => { if (tx === null) return; const dx = e.changedTouches[0].clientX - tx, dy = e.changedTouches[0].clientY - ty; if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) show(idx + (dx < 0 ? 1 : -1)); tx = null; });
  addEventListener("keydown", (e) => {
    if (!lb.hidden) { if (e.key === "Escape") closeLb(); if (e.key === "ArrowLeft") show(idx - 1); if (e.key === "ArrowRight") show(idx + 1); return; }
    if (e.key !== "Escape") return;
    if (!menu.hidden) { setMenu(false); burger.focus(); }
    if (mega.classList.contains("open")) { setMega(false); megaT.focus(); }
  });

  /* калькулятор */
  const calc = $("#calc"); let quote = "";
  if (calc) {
    const area = $("#c-area"), sum = $(".calc-sum"), sumB = $("b", sum), works = $("[data-o=works]"), des = $("[data-o=design]"), out = $(".calc-area b"), go = $(".calc-go");
    const rub = (n) => Math.round(n).toLocaleString("ru-RU") + " ₽", val = (n) => $(`[name=${n}]:checked`, calc);
    let shown = 0, raf;
    const roll = (to) => {
      cancelAnimationFrame(raf);
      const from = shown, t0 = performance.now();
      if (reduce || !from) { shown = to; sumB.textContent = rub(to); return; }
      const step = (t) => { const k = Math.max(0, Math.min(1, (t - t0) / 350)); shown = from + (to - from) * (1 - Math.pow(1 - k, 3)); sumB.textContent = rub(k < 1 ? Math.round(shown / 1000) * 1000 : to); if (k < 1) raf = requestAnimationFrame(step); };
      raf = requestAnimationFrame(step);
    };
    const render = () => {
      const m = +area.value, t = val("c-tariff"), g = val("c-design"), o = val("c-object").value;
      out.textContent = m; area.style.setProperty("--p", ((m - 20) / 230) * 100 + "%"); area.setAttribute("aria-valuetext", m + " м²");
      const tName = t.nextElementSibling.firstChild.textContent, gName = g.nextElementSibling.firstChild.textContent;
      const biz = o === "Коммерческое"; sum.classList.toggle("txt", biz);
      if (biz) { cancelAnimationFrame(raf); shown = 0; sum.firstChild.textContent = ""; sumB.textContent = "Считаем после осмотра"; works.textContent = "по смете"; }
      else { const w = m * t.dataset.price; sum.firstChild.textContent = "от "; works.textContent = "от " + rub(w); roll(w + m * g.dataset.price); }
      des.textContent = g.value === "tech" ? "в подарок" : g.value === "own" ? "ваш" : "от " + rub(m * g.dataset.price);
      quote = `${o}, ${m} м², ${biz ? "" : `тариф «${tName}», `}дизайн-проект: ${gName.toLowerCase()}`;
      go.dataset.type = quote;
    };
    calc.addEventListener("input", render);
    render();
    d.addEventListener("click", (e) => { const a = e.target.closest("[data-tariff]"); if (a) { $(`[name=c-tariff][value=${a.dataset.tariff}]`).checked = true; render(); emit("tariff_select", { tariff: a.dataset.tariff }); } });
  }

  /* заявки. Пока обработчик не подключён (data-endpoint пуст), форма честно сообщает о тестовом режиме */
  const TEL = '<a href="tel:+79265886968">+7 926 588 69 68</a>';
  const fmt = (v) => {
    let n = v.replace(/\D/g, ""); if (/^[78]/.test(n)) n = n.slice(1); n = n.slice(0, 10);
    return n ? "+7 (" + n.slice(0, 3) + (n.length > 2 ? ")" : "") + (n.length > 3 ? " " + n.slice(3, 6) : "") + (n.length > 6 ? "-" + n.slice(6, 8) : "") + (n.length > 8 ? "-" + n.slice(8) : "") : "";
  };
  $$(".lead").forEach((f) => {
    const ph = f.elements.phone, msg = $(".form-msg", f), agree = f.elements.agree;
    const digits = () => ph.value.replace(/\D/g, "").length;
    ph.addEventListener("input", (e) => { if (e.inputType && e.inputType.startsWith("delete")) return; if (ph.selectionStart === ph.value.length) ph.value = fmt(ph.value); });
    ph.addEventListener("blur", () => { ph.value = fmt(ph.value); });
    f.addEventListener("focusin", () => emit("form_start"), { once: true });
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      ph.value = fmt(ph.value);
      const badP = digits() < 11, badA = !agree.checked;
      ph.closest(".fld").classList.toggle("err", badP); ph.setAttribute("aria-invalid", badP);
      agree.closest(".agree").classList.toggle("err", badA); agree.setAttribute("aria-invalid", badA);
      msg.className = "form-msg bad";
      if (badP) { msg.textContent = "Укажите номер полностью: +7 и ещё 10 цифр."; ph.focus(); return; }
      if (badA) { msg.textContent = "Отметьте согласие на обработку данных, без него мы не можем принять заявку."; agree.focus(); return; }
      if (f.elements.website.value) return;
      const v = Object.fromEntries(new FormData(f)); delete v.website; delete v.agree;
      const btn = $("[type=submit]", f), url = f.dataset.endpoint;
      const done = (h, p, extra = "") => { const b = d.createElement("div"); b.className = "lead-wrap-done"; b.tabIndex = -1; b.innerHTML = `<div class="lead-done" role="status"><h3>${h}</h3><p>${p}</p>${extra}<p class="lead-done-alt">Позвонить: ${TEL}</p></div>`; f.replaceWith(b); b.focus(); };
      if (!url) {
        const text = ["Здравствуйте! Хочу обсудить ремонт.", v.name && "Имя: " + v.name, "Телефон: " + v.phone, v.interest || (v.object && [v.object, v.area && v.area + " м²"].filter(Boolean).join(", ")), v.comment].filter(Boolean).join("\n");
        done("Заявка не отправлена", "Это тестовая версия сайта, приём заявок ещё не подключён. Можно передать те же данные в WhatsApp.", `<a class="btn" rel="noopener" href="https://wa.me/79265886968?text=${encodeURIComponent(text)}">Отправить в WhatsApp</a>`);
        return;
      }
      btn.disabled = true; msg.className = "form-msg"; msg.textContent = "Отправляем…";
      try {
        const utm = Object.fromEntries([...new URLSearchParams(location.search)].filter(([k]) => k.startsWith("utm_")));
        const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...v, ...utm, page: location.pathname, form: f.dataset.src }) });
        const j = await r.json();
        if (!r.ok || !j.ok) throw 0;
        emit("form_submit_success"); done("Заявка принята", "Перезвоним в течение рабочего дня.");
      } catch (_) { btn.disabled = false; emit("form_submit_error"); msg.className = "form-msg bad"; msg.innerHTML = "Не получилось отправить. Попробуйте ещё раз или позвоните " + TEL + "."; }
    });
  });

  /* окно заявки */
  const lm = $("#lead-modal"), ctx = $(".lm-ctx", lm);
  d.addEventListener("click", (e) => {
    const a = e.target.closest("[data-lead]");
    if (!a || !plain(e)) return;
    e.preventDefault();
    const t = a.dataset.type || "", f = $(".lead", lm);
    ctx.hidden = !t; ctx.textContent = t; if (f) f.elements.interest.value = t;
    lm.showModal(); lock(true); emit("consultation_open");
  });
  lm.addEventListener("close", () => lock(false));
  lm.addEventListener("click", (e) => { if (e.target === lm || e.target.closest(".lm-x")) lm.close(); });

  d.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]"); if (!a) return;
    const h = a.href;
    emit(h.startsWith("tel:+79265886968") ? "phone_click" : h.startsWith("tel:") ? "secondary_phone_click" : h.startsWith("mailto:") ? "email_click" : h.includes("t.me/") ? "telegram_click" : h.includes("wa.me/") ? "whatsapp_click" : h.includes("yandex.ru/maps") ? "map_click" : "link_click");
  });
  window.__ready = true;
})();
