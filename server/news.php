<?php
// Новости: список /новости/, статьи /news/<адрес>, sitemap-news.xml.
// Очередь пишет schedule.py в ../news-private/queue.json, удаления нет.
date_default_timezone_set('Europe/Moscow');
header('Cache-Control: no-cache');
$root = __DIR__; $priv = dirname($root) . '/news-private';
$C = json_decode((string) @file_get_contents("$priv/config.json"), true) ?: [];
$all = json_decode((string) @file_get_contents("$priv/queue.json"), true) ?: [];
$path = rawurldecode((string) parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH));
$base = $C['base'] ?? 'https://sk-derevyanko.ru'; $P = $C['prefix'] ?? '/news/'; $H = (int) ($C['publish_hour'] ?? 9);
$today = date('Y-m-d'); $hour = (int) date('G');

function h($v) { return htmlspecialchars((string) $v, ENT_QUOTES, 'UTF-8'); }
function rudate($d) {
    $m = ['', 'января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
    [$y, $n, $j] = array_map('intval', explode('-', $d)); return "$j $m[$n] $y";
}
$live = [];
foreach ($all as $r) if ($r['day'] < $today || ($r['day'] === $today && ($hour >= $H || ($r['now'] ?? '') === $today))) $live[$P . $r['slug']] = $r;
uasort($live, fn($a, $b) => strcmp($b['day'], $a['day']));

function page_title($p) {
    global $root, $live;
    if (isset($live[$p])) return $live[$p]['title'];
    if (strpos($p, '..') !== false) return '';
    $f = $root . rtrim($p, '/') . '/index.html';
    if (!is_file($f) || !preg_match('~<title>([^<]*)~', (string) file_get_contents($f, false, null, 0, 6000), $m)) return '';
    return trim(preg_split('~\s+[|—–]\s+~u', html_entity_decode($m[1], ENT_QUOTES, 'UTF-8'))[0]);
}
if ($path === '/sitemap-news.xml') {
    header('Content-Type: application/xml; charset=utf-8');
    echo '<?xml version="1.0" encoding="UTF-8"?>', "\n", '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">';
    foreach ($live as $u => $r) echo '<url><loc>', $base, $u, '</loc><lastmod>', max($r['day'], min($r['modified'] ?? $r['day'], $today)), '</lastmod></url>';
    echo "</urlset>\n"; exit;
}
header('Content-Type: text/html; charset=utf-8');
if ($path === '/новости/') {
    $li = '';
    foreach ($live as $u => $r) $li .= '<li><a href="' . h($u) . '"><time datetime="' . $r['day'] . '">' . rudate($r['day']) . '</time><b>' . h($r['title']) . '</b></a></li>';
    echo str_replace('<!--news-->', $li, (string) file_get_contents("$root/новости/index.html")); exit;
}
$tpl = (string) @file_get_contents("$priv/template.html");
if (!isset($live[$path]) || $tpl === '') { http_response_code(404); readfile("$root/404.html"); exit; }

$r = $live[$path]; $h1 = $r['title']; $st = $r['seo_title'] ?? $h1;
$title = mb_strlen($st, 'UTF-8') <= 55 ? "$st | {$C['brand']}" : $st;
$desc = $r['seo_description'] ?? $r['summary'];
$mod = $r['modified'] ?? ''; if ($mod <= $r['day'] || $mod > $today) $mod = '';

$html = ''; $toc = ''; $n = 0; $list = false;
foreach (preg_split('/\R+/u', trim($r['body'])) as $p) {
    $p = trim($p); if ($p === '') continue;
    if (strncmp($p, '- ', 2) === 0) { if (!$list) { $html .= '<ul>'; $list = true; } $html .= '<li>' . h(substr($p, 2)) . '</li>'; continue; }
    if ($list) { $html .= '</ul>'; $list = false; }
    if (strncmp($p, '### ', 4) === 0) $html .= '<h3>' . h(substr($p, 4)) . '</h3>';
    elseif (strncmp($p, '## ', 3) === 0) { $n++; $t = h(substr($p, 3)); $toc .= "<a href=\"#s$n\">$t</a>"; $html .= "<h2 id=\"s$n\">$t</h2>"; }
    else $html .= '<p>' . h($p) . '</p>';
}
if ($list) $html .= '</ul>';
$src = array_values(array_unique(array_merge([$r['source']], $r['sources'] ?? [])));
if (!empty($C['external_links'])) {
    $html .= '<h3>Источники</h3><ul>';
    foreach ($src as $u) $html .= '<li><a rel="noopener noreferrer nofollow" target="_blank" href="' . h($u) . '">' . h(parse_url($u, PHP_URL_HOST)) . '</a></li>';
    $html .= '</ul>';
}
$rel = '';
foreach ($r['related'] ?? $C['default_related'] ?? [] as $u) if (($t = page_title($u)) !== '') $rel .= '<li><a href="' . h($u) . '">' . h($t) . '</a></li>';
$date = '<time datetime="' . $r['day'] . '">' . rudate($r['day']) . '</time>' . ($mod ? ', обновлено ' . rudate($mod) : '');
$t0 = $r['day'] . 'T' . sprintf('%02d', $H) . ':00:00+03:00';
$org = ['@type' => 'Organization', '@id' => "$base/#org", 'name' => $C['brand'], 'url' => "$base/"];
$ld = ['@context' => 'https://schema.org', '@graph' => [
    ['@type' => 'Article', 'headline' => mb_substr($h1, 0, 110, 'UTF-8'), 'description' => $desc, 'datePublished' => $t0, 'dateModified' => $mod ? "{$mod}T09:00:00+03:00" : $t0,
        'mainEntityOfPage' => $base . $path, 'inLanguage' => 'ru', 'author' => $org, 'publisher' => $org, 'image' => "$base/assets/img/og.jpg", 'citation' => $src],
    ['@type' => 'BreadcrumbList', 'itemListElement' => [
        ['@type' => 'ListItem', 'position' => 1, 'name' => 'Главная', 'item' => "$base/"],
        ['@type' => 'ListItem', 'position' => 2, 'name' => 'Новости', 'item' => $base . '/' . rawurlencode('новости') . '/'],
        ['@type' => 'ListItem', 'position' => 3, 'name' => $h1]]]]];
echo strtr($tpl, [
    'TPL_SLUG' => $r['slug'], 'TPL_TITLE' => h($title), 'TPL_DESC' => h($desc), 'TPL_H1' => h($h1), 'TPL_DATE' => $date, 'TPL_LEAD' => h($r['summary']),
    '"TPL_LD"' => json_encode($ld, JSON_HEX_TAG | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES),
    'TPL_TOC' => $n >= 3 ? '<nav class="toc" aria-label="На странице"><p>На странице</p>' . $toc . '</nav>' : '', 'TPL_BODY' => $html, 'TPL_REL' => $rel,
]);
