<?php
// Заявки с сайта: письмо на почту и копия в ../leads.log (вне папки сайта).
// Адрес можно поменять в ../lead_config.php: <?php return ['mail_to' => 'a@b.ru, c@d.ru'];
declare(strict_types=1);
date_default_timezone_set('Europe/Moscow');
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex');
function out(int $c, bool $ok, string $e = ''): void { http_response_code($c); echo json_encode($ok ? ['ok' => true] : ['ok' => false, 'error' => $e]); exit; }

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') out(405, false, 'method');
$host = 'sk-derevyanko.ru';
$from = parse_url((string) ($_SERVER['HTTP_ORIGIN'] ?? ''), PHP_URL_HOST);
if ($from !== $host) out(403, false, 'origin');
$in = json_decode((string) file_get_contents('php://input', false, null, 0, 20000), true);
if (!is_array($in)) out(400, false, 'json');
$f = static fn(string $k, int $n): string => mb_substr(trim((string) preg_replace('/[\s\p{C}]+/u', ' ', is_scalar($in[$k] ?? '') ? (string) ($in[$k] ?? '') : '')), 0, $n, 'UTF-8');
if (strlen((string) preg_replace('/\D/', '', $f('phone', 40))) !== 11) out(422, false, 'phone');

$dir = dirname(__DIR__); $rl = "$dir/lead_rl"; if (!is_dir($rl)) @mkdir($rl, 0700);
$rf = $rl . '/' . hash('sha256', (string) ($_SERVER['REMOTE_ADDR'] ?? ''));
$hits = array_filter(array_map('intval', @file($rf) ?: []), static fn($t) => $t > time() - 600);
if (count($hits) >= 5) out(429, false, 'rate');
$hits[] = time(); @file_put_contents($rf, implode("\n", $hits), LOCK_EX);

$rows = ['Имя' => $f('name', 80), 'Телефон' => $f('phone', 40), 'Интерес' => $f('interest', 400), 'Объект' => $f('object', 60), 'Площадь, м²' => $f('area', 10),
    'Комментарий' => $f('comment', 400), 'Страница' => $f('page', 300), 'Форма' => $f('form', 20)];
foreach (['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'] as $k) $rows[$k] = $f($k, 150);
$text = "Заявка с сайта $host\n\n";
foreach (array_filter($rows, 'strlen') as $k => $v) $text .= "$k: $v\n";
$text .= "\n" . date('d.m.Y H:i') . ' МСК';
@file_put_contents("$dir/leads.log", date('c') . "\t" . str_replace("\n", ' | ', $text) . "\n", FILE_APPEND | LOCK_EX);

$cfg = is_file("$dir/lead_config.php") ? include "$dir/lead_config.php" : [];
$ok = @mail($cfg['mail_to'] ?? "info@$host", '=?UTF-8?B?' . base64_encode('Заявка с сайта: ' . $rows['Телефон']) . '?=', chunk_split(base64_encode($text)),
    "From: =?UTF-8?B?" . base64_encode('Сайт СК Деревянко') . "?= <noreply@$host>\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64");
$ok ? out(200, true) : out(502, false, 'send');
