# СК Деревянко: новая версия сайта

Превью: https://pizko.github.io/sk-derevyanko-next/ (закрыто от индексации, заявки в тестовом режиме).

Статический сайт: 89 страниц, без фреймворков. Нужен только Python 3.12.

```
python3 src/build.py                    # превью → dist/
python3 tests/check.py                  # ссылки, контакты, заголовки, noindex, SVG
python3 src/build.py --env production --lead-endpoint /send   # боевая сборка
python3 tests/check.py --env production
python3 -m http.server -d dist 8000     # посмотреть локально
node tests/browser.cjs http://127.0.0.1:8000/   # проверка в Chromium
```

| Что поменять | Где |
|---|---|
| Телефоны, адрес, соцсети | `src/data/company.json` |
| Цены и тарифы | `src/data/prices.json`, см. «Как поменять цену» |
| Проекты | `src/data/projects.json`, фото в `public/assets/img/pf/` |
| Группы услуг | `src/data/services.json` |
| Тексты услуг и статей | `src/content/pages/`, `src/content/articles/` |
| Черновики страниц (видны только в превью) | `src/content/drafts/`: после «да» перенести в `pages/` |
| Анимации дизайн-проектов | `public/assets/animations/` (оригиналы, тест сверяет их побайтно) |

Каждый push в `main` проверяет обе сборки и публикует превью.

## Как поменять цену

1. В `src/data/prices.json` поменять `price` у нужной строки и дату `as_of`.
2. `python3 src/build.py --env production && python3 tests/check.py --env production`.
3. Выложить сборку. Главная, цены, калькулятор, услуги, заголовки для поиска, вопросы, расчёты по площади, микроразметка и `llms.txt` обновятся сами.

В текстах цену не писать цифрами: `{{standard}}`, `{{designer}}`, `{{individual}}`, `{{tech}}`, `{{full}}`, с площадью `{{standard*60}}`, дата `{{date}}`. Проверка не пропустит цену, вписанную руками. Статьи `/news/` живут в очереди на сервере и в этот файл не входят.

## Боевой сайт

Сайт работает на https://sk-derevyanko.ru с 28.12.2026. Push в `main` обновляет только превью.

- `dist/` из боевой сборки кладётся в `public_html`, `dist-private/news-private/template.html` в `news-private` рядом с ним.
- `news-private/queue.json` и `history/` при выкладке не трогать: там новости.
- Заявки: `server/send.php`, письмо и копия в `leads.log` рядом с папкой сайта.
- Новости: `server/news.php`, очередь ведёт `schedule.py`, первые 60 новостей по одной в день в 09:00 МСК, дальше раз в 3 дня.
