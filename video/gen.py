# TRAI — автоматические ролики: история рынка за неделю или тема про золото (Gemini с поиском Google) → сценарий RU/EN/UZ →
# голос Gemini (время слов — Whisper) → кадры (scene2.html для историй, scene.html для золота) → эффекты → сведение → Telegram.
#   python3 video/gen.py --count 2 --langs ru,en,uz            — истории рынка (по умолчанию --mode story)
#   python3 video/gen.py --mode gold --formats levels          — старые темы про золото
#   python3 video/gen.py --mock [--mode gold]                  — без сети: проверочный сценарий и тишина вместо голоса
# Ключи берутся из переменных окружения: GEMINI_SCRIPT_KEY, AZURE_SPEECH_KEY, AZURE_SPEECH_REGION, TG_BOT_TOKEN, TG_REVIEW_CHAT.
import argparse, datetime, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, 'out')
HIST = os.path.join(HERE, 'history.json')
SR = 48000
LANGS_ALL = ['ru', 'en', 'uz']
VOICES = {'ru': os.environ.get('VOICE_RU', 'ru-RU-DmitryNeural'), 'en': os.environ.get('VOICE_EN', 'en-US-AndrewNeural'), 'uz': os.environ.get('VOICE_UZ', 'uz-UZ-SardorNeural')}
RATE = os.environ.get('VOICE_RATE', '+6%')
DISCLAIMER = {'ru': 'Не является финансовой рекомендацией', 'en': 'Not financial advice', 'uz': 'Moliyaviy maslahat emas'}
DISCLAIMER_SHORT = {'ru': 'Не финансовый совет', 'en': 'Not financial advice', 'uz': 'Moliyaviy maslahat emas'}
TAGLINE = {'ru': 'ИИ-агенты для торговли золотом', 'en': 'AI agents for gold trading', 'uz': 'Oltin savdosi uchun AI agentlar'}
FORMATS = {
    'levels': 'карта рынка золота на сегодня по данным TRAI: где скопилась ликвидность (стопы толпы выше и ниже цены), ключевые уровни поддержки и сопротивления, VWAP, дневной диапазон ATR — куда цене логичнее сходить и почему; конкретные цены',
    'news': 'ближайшее важное событие для золота из календаря TRAI (ФРС, CPI, NFP и т.п.) и как золото реагировало на такие события в прошлые разы — средний ход, направление, ловушки; плюс что сейчас говорят новости',
    'pattern': 'фигура или импульс на реальном графике золота прямо сейчас (по свечам TRAI): что это за фигура, где подтверждение, где стоп и цель, что ломает сценарий; если явной фигуры нет — разбор последнего импульса и откуда он пришёл (сбор ликвидности, пробой уровня)',
    'options': 'опционы на золото по данным TRAI: где стоят стены коллов и путов, уровень переключения гаммы, ожидаемый ход на день — как маркетмейкеры «держат» цену и где возможен резкий разгон',
    'hype': 'главная громкая новость последних дней из заголовков ниже (выборы, ФРС, войны, тарифы, крупные события) и как она уже повлияла на золото: что было с ценой, где сработали стопы, что говорят опционы и уровни TRAI; нейтрально, без политических оценок',
    'indicators': 'технический разбор по индикаторам TRAI прямо сейчас: RSI, EMA 50/200, тренд по таймфреймам, ATR, объём и VWAP — что они вместе говорят о следующем движении и где сценарий ломается',
    'fact': 'малоизвестный, но проверяемый факт о золоте, который меняет взгляд на рынок (центробанки, потоки денег, исторические аналогии с сегодняшней ситуацией по данным TRAI)',
}
MODELS = [m for m in os.environ.get('SCRIPT_MODELS', 'gemini-3.8-flash,gemini-3.5-flash,gemini-flash-latest,gemini-3.5-flash-lite,gemini-flash-lite-latest,gemini-2.5-flash').split(',') if m]


def log(*a): print(*a, flush=True)


# ---------- Gemini ----------
def gemini(body, timeout=120, models=None, tries=3):
    key = os.environ['GEMINI_SCRIPT_KEY']; last = None; errs = []
    for m in (models or MODELS):
        for attempt in range(tries):
            try:
                b2 = json.loads(json.dumps(body))
                if m.startswith('gemini-3'): b2.setdefault('generationConfig', {})['thinkingConfig'] = {'thinkingLevel': 'low'}
                req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}',
                                             data=json.dumps(b2).encode(), headers={'content-type': 'application/json'})
                with urllib.request.urlopen(req, timeout=timeout) as r: j = json.load(r)
                c = (j.get('candidates') or [{}])[0]
                txt = ''.join(p.get('text', '') for p in (c.get('content') or {}).get('parts', []) if not p.get('thought'))
                if c.get('finishReason') == 'MAX_TOKENS':
                    errs.append(f'{m}: ответ обрезан ({len(txt)} знаков)'); gc = body.setdefault('generationConfig', {}); gc['maxOutputTokens'] = min(65536, gc.get('maxOutputTokens', 8192) * 2); continue
                if txt.strip(): return txt, c, m
                last = f'{m}: пустой ответ {c.get("finishReason")}'
            except urllib.error.HTTPError as e:
                last = f'{m}: HTTP {e.code} {e.read()[:300]!r}'; errs.append(last[:160])
                if e.code in (400, 403, 404): break   # модель недоступна этому ключу — следующая
            except Exception as e:
                last = f'{m}: {e}'
            time.sleep(4 * (attempt + 1))
    raise RuntimeError('Gemini не ответил: ' + ' | '.join(e.split('\\n')[0] for e in errs[-8:]) if errs else str(last))


def gold_price():
    try:  # вечный контракт Gate XAU_USDT (тот же источник живой цены, что на сайте)
        with urllib.request.urlopen(urllib.request.Request('https://api.gateio.ws/api/v4/futures/usdt/tickers?contract=XAU_USDT', headers={'user-agent': 'trai-video'}), timeout=15) as r:
            p = float(json.load(r)[0]['last'])
        if p > 500: return p
    except Exception as e: log('цена Gate:', e)
    for u in ('https://trai-agent.com/api/data?part=tick', 'https://trai-xau-agent.vercel.app/api/data?part=tick'):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'trai-video'}), timeout=15) as r: p = json.load(r).get('price')
            if p: return float(p)
        except Exception as e: log('цена с сайта:', u, e)
    return None


SITE = (os.environ.get('SITE_API') or 'https://trai-gold-git-dev-steyn1.vercel.app').rstrip('/')


def site(part, q=''):
    # данные сайта TRAI: ключ — HMAC токена бота (тот же расчёт в api/data.js), сам токен по сети не уходит
    import hashlib, hmac
    tok = os.environ.get('TG_BOT_TOKEN') or ''
    h = {'user-agent': 'trai-video', 'x-trai-video': hmac.new(tok.encode(), b'trai-video-v1', hashlib.sha256).hexdigest()} if tok else {'user-agent': 'trai-video'}
    try:
        with urllib.request.urlopen(urllib.request.Request(f'{SITE}/api/data?part={part}{q}', headers=h), timeout=60) as r: return json.load(r)
    except Exception as e:
        log('данные сайта', part, e); return None


def slim(o, depth=0):
    # для подсказки модели: без длинных массивов свечей, числа покороче
    if isinstance(o, dict): return {k: slim(v, depth + 1) for k, v in o.items() if k not in ('chart', 'spark', 'bars', 'vol', 'z', 'times', 'close', 'prices', 'strikes', 'profile', 'h1', 'm5', 'm15', 'vol5')}
    if isinstance(o, list): return [slim(v, depth + 1) for v in o[:12]]
    if isinstance(o, float): return round(o, 2)
    return o


DATA = {}


def load_data():
    if DATA: return DATA
    m = site('market'); DATA['market'] = m
    for k in ('calendar', 'evreact', 'news', 'gamma', 'macro'): DATA[k] = site(k)
    DATA['gamma_hist'] = site('gamma_hist', '&tf=1h')
    DATA['bars'] = (m or {}).get('chart', {}).get('h1') if m else None
    if not DATA['bars']:  # свечи с Gate, если сайт недоступен
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.gateio.ws/api/v4/futures/usdt/candlesticks?contract=XAU_USDT&interval=1h&limit=200', headers={'user-agent': 'trai-video'}), timeout=20) as r:
                DATA['bars'] = [[int(c['t']), float(c['o']), float(c['h']), float(c['l']), float(c['c'])] for c in json.load(r)]
        except Exception as e: log('свечи Gate:', e)
    return DATA


def rss(url, n=12):
    import xml.etree.ElementTree as ET
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'user-agent': 'Mozilla/5.0 trai-video'}), timeout=20) as r: root = ET.fromstring(r.read())
        return [f"{(i.findtext('pubDate') or '')[:16]} · {i.findtext('title')}" for i in root.iter('item')][:n]
    except Exception as e:
        log('новости RSS:', e); return []


def web_brief():
    # Свежий интернет без ключей: Google News (заголовки за последние дни) + по ключам, если добавлены: YouTube (что набирает просмотры), Tavily (поиск)
    out = []
    for q, hl in (('gold price when:2d', 'en-US&gl=US&ceid=US:en'), ('XAUUSD OR "gold futures" when:2d', 'en-US&gl=US&ceid=US:en'), ('Fed OR inflation OR election markets when:2d', 'en-US&gl=US&ceid=US:en'), ('золото цена when:3d', 'ru&gl=RU&ceid=RU:ru')):
        items = rss('https://news.google.com/rss/search?q=' + urllib.parse.quote(q) + '&hl=' + hl, 10)
        if items: out.append(f'— Google News «{q}»:\n' + '\n'.join(items))
    yk = os.environ.get('YOUTUBE_API_KEY')
    if yk:
        try:
            after = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ'); vids = []
            for q in ('gold trading', 'XAUUSD', 'золото трейдинг'):
                u = 'https://www.googleapis.com/youtube/v3/search?' + urllib.parse.urlencode({'part': 'snippet', 'q': q + ' #shorts', 'type': 'video', 'videoDuration': 'short', 'order': 'viewCount', 'publishedAfter': after, 'maxResults': 8, 'key': yk})
                with urllib.request.urlopen(u, timeout=20) as r: vids += [i['snippet']['title'] for i in json.load(r).get('items', [])]
            if vids: out.append('— Самые просматриваемые Shorts про золото и трейдинг за неделю (YouTube):\n' + '\n'.join(dict.fromkeys(vids)))
        except Exception as e: log('YouTube:', e)
    tk = os.environ.get('TAVILY_API_KEY')
    if tk:
        try:
            req = urllib.request.Request('https://api.tavily.com/search', data=json.dumps({'api_key': tk, 'query': 'gold price news today drivers', 'topic': 'news', 'days': 2, 'max_results': 6}).encode(), headers={'content-type': 'application/json'})
            with urllib.request.urlopen(req, timeout=30) as r: res = json.load(r).get('results', [])
            if res: out.append('— Поиск по интернету (Tavily):\n' + '\n'.join(f"{x.get('title')}: {(x.get('content') or '')[:300]}" for x in res))
        except Exception as e: log('Tavily:', e)
    return '\n\n'.join(out)


def groq_search(fmt):
    # Groq Compound: модель сама ищет в интернете (бесплатный ключ) — свежие новости и цифры по теме ролика
    key = os.environ.get('GROQ_API_KEY')
    if not key: return ''
    q = (f'Today is {datetime.date.today().isoformat()}. Search the web and give a factual brief (in Russian) for a short video about gold (XAU/USD). '
         f'Topic type: {FORMATS[fmt]}. Include: the 5–8 most important fresh facts with exact numbers and dates, what moved gold in the last 3 days and why, '
         'the biggest market news people discuss right now, and which gold/trading topics are trending in Shorts/Reels/TikTok. Name the source for each fact.')
    for model in ('groq/compound', 'groq/compound-mini'):
        try:
            req = urllib.request.Request('https://api.groq.com/openai/v1/chat/completions', data=json.dumps({'model': model, 'messages': [{'role': 'user', 'content': q}], 'max_tokens': 2500}).encode(),
                                         headers={'content-type': 'application/json', 'authorization': 'Bearer ' + key, 'user-agent': 'trai-video'})
            with urllib.request.urlopen(req, timeout=120) as r: j = json.load(r)
            txt = j['choices'][0]['message'].get('content') or ''
            if txt.strip(): log(f'поиск Groq ({model}):', txt[:300].replace('\n', ' ')); return txt[:7000]
        except urllib.error.HTTPError as e: log('Groq:', model, e.code, e.read()[:200])
        except Exception as e: log('Groq:', model, e)
    return ''


# Какие данные и какие сцены подходят каждой теме: в одном ролике — одна линия, без мешанины (новости без гаммы и индикаторов)
TOPIC = {
    'levels': (('market',), 'hook, chart, big, percent, list, compare, ask'),
    'hype': (('news', 'calendar', 'evreact', 'macro'), 'hook, photo, bars, line, big, percent, list, chart (не больше одной), ask'),
    'news': (('calendar', 'evreact', 'news', 'macro'), 'hook, photo, bars, line, big, percent, list, ask'),
    'pattern': (('market',), 'hook, chart, pattern, list, percent, ask'),
    'indicators': (('market',), 'hook, chart, list, percent, big, ask'),
    'options': (('gamma', 'market'), 'hook, gamma3d, walls, chart, big, ask'),
    'fact': (('news', 'macro'), 'hook, photo, big, compare, percent, line, list, ask'),
}


def data_brief(fmt=None):
    d = load_data(); parts = []; keep = TOPIC.get(fmt, (None,))[0] if fmt else None
    for k, title in (('market', 'Рынок (цена, уровни, ликвидность, техника, профиль объёма, ATR)'), ('gamma', 'Опционы (стены, флип, ожидаемый ход)'), ('calendar', 'Календарь событий'),
                     ('evreact', 'Как золото реагировало на события раньше'), ('news', 'Новости'), ('macro', 'Межрынок')):
        if keep and k not in keep:
            if k == 'market' and d.get('market'): parts.append(f"### Текущая цена золота: {(d['market'] or {}).get('price')}")
            continue
        if d.get(k): parts.append(f'### {title}\n' + json.dumps(slim(d[k]), ensure_ascii=False)[:6000])
    b = d.get('bars') or []
    if b and (not keep or 'market' in keep): parts.append('### Последние часовые свечи (время, открытие, макс, мин, закрытие), 48 шт.\n' + json.dumps([[x[0], round(x[1], 1), round(x[2], 1), round(x[3], 1), round(x[4], 1)] for x in b[-48:]]))
    return '\n\n'.join(parts)


def research(fmt, recent):
    today = datetime.date.today().isoformat(); px = gold_price()
    prompt = (f'Сегодня {today}. Подбери ОДНУ тему для короткого вертикального ролика (30 секунд) аккаунта TRAI про золото (XAU/USD).\n'
              f'Формат: {FORMATS[fmt]}.\n'
              f'Не повторяй темы, которые уже были: {"; ".join(recent[-40:]) or "—"}.\n'
              + (f'Текущая цена золота (спот XAU/USD, данные TRAI на {today}): ${px:,.0f} за унцию — используй её для всех расчётов в долларах.\n' if px else '') +
              'Ниже — живые данные сайта TRAI (наши ИИ-агенты). Это главный источник: опирайся на них, цитируй точные цены и уровни.\n\n' + (data_brief(fmt) or '(данные сайта недоступны)') + '\n\n'
              'Свежие новости и что сейчас популярно в интернете:\n' + (web_brief() or '(нет)') + '\n\n'
              + (lambda g: ('Поиск по интернету (Groq, с источниками):\n' + g + '\n\n') if g else '')(groq_search(fmt)) +
              'Если доступен поиск Google — добавь свежие проверенные цифры и новости по теме. '
              'Тема должна цеплять с первой секунды: не банальщина, которую все знают, а глубокий разбор, как делают профессиональные трейдеры — ликвидность, поток, реакция на новости, конкретные цены. '
              'Ответь по-русски: 1) тема одной строкой; 2) 6–10 фактов с точными цифрами и датами, у каждого — источник (название сайта); '
              '3) текущая цена золота и дата. Только проверенные данные, без выдумок; если цифру не нашёл — не пиши её.')
    body = {'contents': [{'role': 'user', 'parts': [{'text': prompt}]}], 'tools': [{'google_search': {}}], 'generationConfig': {'temperature': 0.7, 'maxOutputTokens': 8000}}
    try: txt, cand, model = gemini(body)
    except Exception as e:  # поиск Google недоступен ключу — без поиска, но предупреждаем в подписи
        log('поиск Google не сработал:', e); body.pop('tools'); txt, cand, model = gemini(body); model += ' (без поиска — проверь цифры!)'
    src = []
    for ch in ((cand.get('groundingMetadata') or {}).get('groundingChunks') or []):
        w = ch.get('web') or {}
        if w.get('title') and w.get('title') not in src: src.append(w['title'])
    return txt, src[:8], model


TXT = lambda: {'type': 'STRING'}
LANG_TEXT = {'type': 'OBJECT', 'properties': {
    'say': TXT(), 'kicker': TXT(), 'title': TXT(), 'label': TXT(), 'prefix': TXT(), 'suffix': TXT(), 'sub': TXT(), 'source': TXT(), 'badge': TXT(),
    'a_label': TXT(), 'a_display': TXT(), 'b_label': TXT(), 'b_display': TXT(), 'mark_label': TXT(), 'start_label': TXT(), 'end_label': TXT(),
    'level_label': TXT(), 'cta': TXT(), 'calendar': TXT(), 'zone_label': TXT(), 'call_label': TXT(), 'put_label': TXT(), 'level_labels': {'type': 'ARRAY', 'items': TXT()},
    'items': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {'label': TXT(), 'display': TXT()}}},
    'list': {'type': 'ARRAY', 'items': TXT()}, 'options': {'type': 'ARRAY', 'items': TXT()}, 'keys': {'type': 'ARRAY', 'items': TXT()}},
    'required': ['say']}
SCHEMA = {'type': 'OBJECT', 'required': ['topic', 'scenes', 'post'], 'properties': {
    'topic': TXT(),
    'post': {'type': 'OBJECT', 'properties': {l: {'type': 'OBJECT', 'properties': {'caption': TXT(), 'hashtags': TXT()}} for l in LANGS_ALL}},
    'scenes': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'required': ['type', 'ru', 'en', 'uz'], 'properties': {
        'type': {'type': 'STRING', 'enum': ['hook', 'photo', 'chart', 'gamma3d', 'walls', 'big', 'compare', 'percent', 'bars', 'line', 'pattern', 'list', 'ask']},
        'levels': {'type': 'ARRAY', 'items': {'type': 'NUMBER'}}, 'tones': {'type': 'ARRAY', 'items': {'type': 'STRING', 'enum': ['up', 'down', 'blue', 'gold', 'violet']}},
        'photo_query': {'type': 'STRING'}, 'zone': {'type': 'ARRAY', 'items': {'type': 'NUMBER'}}, 'dir': {'type': 'STRING', 'enum': ['up', 'down', 'none']}, 'hours': {'type': 'INTEGER'},
        'art': {'type': 'STRING', 'enum': ['ingots', 'chart_up', 'chart_down', 'calendar', 'question']},
        'kind': {'type': 'STRING', 'enum': ['double_top', 'double_bottom', 'head_shoulders', 'inv_head_shoulders', 'triangle_asc', 'triangle_desc', 'bull_flag', 'bear_flag', 'breakout']},
        'value': {'type': 'NUMBER'}, 'decimals': {'type': 'INTEGER'}, 'pct': {'type': 'NUMBER'},
        'a_value': {'type': 'NUMBER'}, 'b_value': {'type': 'NUMBER'},
        'values': {'type': 'ARRAY', 'items': {'type': 'NUMBER'}}, 'points': {'type': 'ARRAY', 'items': {'type': 'NUMBER'}}, 'mark': {'type': 'INTEGER'},
        'ru': LANG_TEXT, 'en': LANG_TEXT, 'uz': LANG_TEXT}}}}}

RULES = '''Ты сценарист вирусных коротких роликов (Reels, TikTok, Shorts) аккаунта TRAI — ИИ-агенты для торговли золотом.
Цель роликов — привлекать трейдеров: показывать то, чего нет у других (ликвидность, поток ордеров, опционы, реакция на новости, точные уровни),
как профессиональный аналитик, а не пересказ банальностей. Используй ТОЛЬКО цифры из фактов и данных TRAI, ничего не выдумывай.

Темп: 7–9 сцен, в каждой одна мысль и одно предложение диктора (6–11 слов, 3–4 секунды). Не перегружай: в ролике 4–6 цифр всего,
в одной фразе — не больше одной цифры. Лучше меньше фактов, но понятно и с выводом, чем много цифр подряд.
ОДНА ЛИНИЯ: ролик раскрывает одну тему от начала до конца. Ролик про новости — только новости, что предстоит, как рынок реагировал раньше
и что это значит для золота; не вставляй туда гамму, индикаторы и технический анализ. Ролик про опционы — про опционы, и т.д.
Разрешённые типы сцен для этой темы указаны ниже — используй только их.
Первая сцена — type "hook": цепляющий вопрос или сильное утверждение за 2–3 секунды (art по смыслу; для рынка сейчас — chart_up/chart_down).
Последняя — type "ask": НЕ вопрос, а призыв написать слово в комментариях. title — одно КОДОВОЕ слово по-английски заглавными, одинаковое во всех языках
(по умолчанию GOLD; можно слово темы ролика: FED, GAMMA, LEVELS, но короткое и из ролика); options — пустой список []; kicker — «Напиши в комментариях» на нужном языке;
cta — «и я пришлю подробный разбор» на нужном языке. say: «Напиши в комментариях GOLD — и я пришлю подробный разбор» (на нужном языке, кодовое слово — как в title).
Между ними — сцены-картинки:
- chart — НАСТОЯЩИЙ график золота (свечи подставятся сами): hours — сколько последних часов показать (24–96); levels — до 4 цен уровней из данных TRAI,
  tones — цвет каждого (up — поддержка, down — сопротивление, blue — ликвидность/стопы, gold — вход/VWAP, violet — опционы); level_labels — короткие подписи
  («Стопы покупателей», «Стена коллов», «VWAP»); zone — [низ, верх] зоны (например, куда цене логичнее сходить), zone_label; dir — куда стрелка (up/down/none).
  Используй chart 2–4 раза в роликах про рынок, уровни, опционы и фигуры — каждый раз с новым акцентом.
- photo — фотография по теме (здание ФРС, слитки, рудник, хранилище, нефтяная вышка, биржа, город, карта): photo_query — 2–4 английских слова для поиска
  на Wikimedia Commons, БЕЗ людей и лиц (не имена политиков и не «portrait»). Хорошо для новостей и фактов.
- gamma3d — 3D-поверхность гаммы опционов с сайта TRAI (данные подставятся сами), walls — стены опционов по страйкам (call_label/put_label — подписи стен,
  например «Стена коллов», «Стена путов»). Используй их, когда речь про опционы, гамму, маркетмейкеров.
- big (одно крупное число: value, decimals, prefix/suffix), compare (два столбика: a_value/b_value, a_label/a_display, b_label/b_display, badge «×18»),
  percent (кольцо: pct 0–100, label, sub), bars (2–5 полос: values + items label/display; можно отрицательные — реакция цены в % на прошлые события),
  line (points 8–20 чисел, mark — номер точки события, mark_label, start_label, end_label), pattern (схема фигуры: kind, level_label), list (2–4 пункта до 28 символов).

Тексты для каждого языка (ru, en, uz — узбекский латиницей):
- say — что говорит диктор в этой сцене: одно живое предложение, разговорно, с интригой, как блогер-трейдер. Числа цифрами («4 120», «3 раза», «1,8%»).
  Весь текст озвучки всех сцен вместе: русский 55–70 слов, английский 55–68, узбекский 45–58 — это 30–36 секунд спокойной речи. Не длиннее!
- kicker — маленькая подпись капсом над заголовком (до 32 символов), title — крупный заголовок (до 16 символов в строке, можно 2 строки через \\n).
- source — откуда цифры (например «данные TRAI, 08.11» или «World Gold Council, 2025»), пусто если цифр нет.
- keys — 1–2 главных слова из say для подсветки в субтитрах (точно как в say).
- для hook с art "calendar" — calendar: дата или короткая надпись (до 6 символов, например «12.11»).
Тему и подачу выбирай с оглядкой на то, что сейчас обсуждают и что набирает просмотры (новости и популярные ролики ниже в фактах) — цепляй хайп, но давай нашу глубину.
Все надписи (kicker, title, подписи) — на языке ролика: в русском ролике по-русски (не «SELL-STOP POOL», а «Стопы продавцов»), термины CVD/VWAP/ATR можно.
Цены в тексте — целыми числами без копеек («4 034», а не «4033.87»).
Без поучений и школьных фраз: никаких «помните», «запомните», «важно понимать», «друзья», «давайте разберём» — сразу суть, как сильный блогер-трейдер.
У каждой сцены обязательно заполни её данные: percent — pct (0–100), big — value, compare — a_value/b_value и a_display/b_display, bars — values и items, list — list, ask — options.
Политику освещай нейтрально: только влияние на рынок, без оценок партий и политиков.
Это не финансовый совет — не обещай прибыль, говори «сценарий», «вероятнее», «цель», «стоп».
Переводы — не дословные: естественно для носителя, те же цифры. Узбекский — современный, понятный молодёжи.
post — подпись к ролику для соцсетей на каждом языке (2–3 предложения + призыв зайти в бота @trai_agent_bot, без хэштегов) и hashtags (5–8 штук).'''


def make_script(facts, fmt):
    msg = RULES + f'\n\nФормат ролика: {FORMATS[fmt]}\nРазрешённые типы сцен: {TOPIC[fmt][1]}\n\nФакты:\n{facts}'
    gc = {'temperature': 0.8, 'maxOutputTokens': 16384, 'responseMimeType': 'application/json'}
    try: txt, _, model = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg}]}], 'generationConfig': {**gc, 'responseSchema': SCHEMA}}, timeout=180)
    except Exception as e:  # схему не приняли — та же структура описанием в запросе
        log('схема не принята:', e)
        txt, _, model = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg + '\n\nОтветь JSON строго по этой схеме:\n' + json.dumps(SCHEMA, ensure_ascii=False)}]}], 'generationConfig': gc}, timeout=180)
    txt = txt.strip().removeprefix('```json').removeprefix('```').removesuffix('```')
    sc = json.loads(txt)
    if not sc.get('scenes') or len(sc['scenes']) < 4: raise RuntimeError('слишком короткий сценарий')
    # Модель любит длинные фразы — проверяем и при необходимости просим сократить (ролик должен быть 30–40 с)
    for _ in range(2):
        wl = [len((x.get('ru') or {}).get('say', '').split()) for x in sc['scenes']]
        if sum(wl) <= 75 and max(wl) <= 12: break
        log(f'сценарий длинный ({sum(wl)} слов, самая длинная фраза {max(wl)}) — сокращаю')
        msg2 = ('Сократи этот сценарий: каждая фраза say — 6–11 слов на русском (английский и узбекский — так же коротко), весь русский текст 55–70 слов, не больше одной цифры во фразе. '
                'Сохрани смысл, цифры, интригу, типы сцен и все остальные поля без изменений. Верни тот же JSON.\n\n' + json.dumps(sc, ensure_ascii=False))
        try:
            t2, _, _ = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg2}]}], 'generationConfig': {**gc, 'responseSchema': SCHEMA}}, timeout=180)
            sc2 = json.loads(t2.strip().removeprefix('```json').removeprefix('```').removesuffix('```'))
            if len(sc2.get('scenes') or []) >= 4: sc = sc2
        except Exception as e: log('сократить не вышло:', e); break
    return sc, model


# ---------- Озвучка ElevenLabs (если есть ключ): живые голоса, время каждой буквы → время слов ----------
ELEVEN_VOICES = {'ru': os.environ.get('ELEVEN_VOICE_RU') or 'ws3YyKFd5whKb21yaXES', 'en': os.environ.get('ELEVEN_VOICE_EN') or '', 'uz': os.environ.get('ELEVEN_VOICE_UZ') or ''}
ELEVEN_MODEL = os.environ.get('ELEVEN_MODEL') or 'eleven_v3'


def tts_eleven(text, lang, path):
    import base64
    vid = ELEVEN_VOICES.get(lang) or ELEVEN_VOICES['ru']  # один голос на все языки, если свои не заданы — модель многоязычная
    body = {'text': text, 'model_id': ELEVEN_MODEL, 'language_code': lang}
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(f'https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128',
                                         data=json.dumps(body).encode(), headers={'content-type': 'application/json', 'xi-api-key': os.environ['ELEVENLABS_API_KEY']})
            with urllib.request.urlopen(req, timeout=120) as r: j = json.load(r)
            break
        except urllib.error.HTTPError as e:
            last = f'HTTP {e.code} {e.read()[:300]!r}'
            if e.code == 400 and 'language_code' in body: body.pop('language_code'); continue  # модель без выбора языка
            if e.code in (401, 402, 403): raise RuntimeError('ElevenLabs: ' + last)
            time.sleep(5 * (attempt + 1))
    else: raise RuntimeError('ElevenLabs: ' + str(last))
    mp3 = path[:-4] + '.mp3'; open(mp3, 'wb').write(base64.b64decode(j['audio_base64']))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-ar', str(SR), '-ac', '1', path], check=True)
    al = j.get('alignment') or j.get('normalized_alignment') or {}
    words, cur, st = [], '', None
    for ch, t0 in zip(al.get('characters', []), al.get('character_start_times_seconds', [])):
        if ch.isspace():
            if cur: words.append([cur, st]); cur = ''
        else:
            if not cur: st = t0
            cur += ch
    if cur: words.append([cur, st])
    return words


# ---------- Озвучка Gemini TTS (бесплатный ключ): весь текст одним куском, выразительно; время слов — Whisper ----------
TTS_MODELS = [m for m in (os.environ.get('TTS_MODELS') or 'gemini-3.8-flash-lite-tts,gemini-3.1-flash-tts-preview,gemini-2.5-flash-preview-tts').split(',') if m]
STYLE = {
    'ru': 'Ты рассказчик популярного канала о рынках. Говори по-русски низким, мужественным, уверенным голосом — спокойно, но живо, как будто рассказываешь другу интересную историю: с интонацией, без монотонности и без крика. Первую фразу — с лёгким напряжением, чтобы зацепить. Темп спокойный и размеренный, как у хорошего рассказчика: не торопись, держи интригу; короткая пауза на запятых, пауза подольше на точках. Перед главной цифрой — маленькая пауза, саму цифру выдели голосом. Очень чёткая дикция: каждое слово и каждую цифру произноси полностью, с первого звука. Между строками — короткая пауза. Читай ТОЛЬКО текст пользователя, ничего не добавляй.',
    'en': 'You are the narrator of a popular markets channel. Speak English in a low, masculine, confident voice — calm but alive, like telling a friend a gripping story: natural intonation, never monotone, never shouting. Give the first line a touch of tension to hook the listener. Calm, unhurried storytelling pace: never rush, build intrigue; brief pauses at commas, longer pauses at periods. A tiny pause before the key number, then stress the number. Crisp diction: pronounce every word fully from its first sound. Short pause between lines. Read ONLY the user text, add nothing.',
    'uz': "Siz bozorlar haqidagi mashhur kanal hikoyachisisiz. O'zbek tilida past, erkakcha, ishonchli ovozda gapiring — xotirjam, lekin jonli, do'stingizga qiziqarli voqeani aytib berayotgandek: intonatsiya bilan, bir xil ohangda emas. Birinchi gapni biroz taranglik bilan ayting. Xotirjam, shoshilmasdan, yaxshi hikoyachi kabi gapiring: qiziqishni saqlang; vergulda qisqa pauza, nuqtada uzunroq pauza qiling. Muhim raqamdan oldin kichik pauza qiling va raqamni ovoz bilan ajrating. Har bir so'zni birinchi tovushidan boshlab aniq talaffuz qiling. Satrlar orasida qisqa pauza. FAQAT foydalanuvchi matnini o'qing, hech narsa qo'shmang.",
}


# Один и тот же голос на каждый язык во всех роликах (поменять — переменные GEMINI_VOICE_RU / _EN / _UZ в GitHub)
# Голоса выбраны по роликам (одно и то же имя голоса на разных моделях звучит по-разному, поэтому закреплена и модель):
# en — Algenib на gemini-3.1-flash-tts-preview (ролик «H4 up vs D1 down»), uz — Fenrir на gemini-3.8-flash-lite-tts (ролик 07.11 22:24),
# ru — Fenrir на gemini-3.8-flash-lite-tts (не запинается), манера — спокойнее, как у английского
VOICE_DEFAULT = {'ru': 'Fenrir', 'en': 'Algenib', 'uz': 'Fenrir'}
MODEL_DEFAULT = {'ru': 'gemini-3.8-flash-lite-tts', 'en': 'gemini-3.1-flash-tts-preview', 'uz': 'gemini-3.8-flash-lite-tts'}


def tighten(a, max_gap=0.16, tempo=1.0, work=None, line_gap=0.34):
    # паузы на запятых (до 0,45 с) укорачиваем до max_gap, паузы между строками (слайдами) — до line_gap: мини-пауза между слайдами остаётся
    win = int(0.01 * SR); n = len(a) // win
    if n < 10: return a
    rms = np.sqrt(np.mean(a[:n * win].reshape(n, win) ** 2, axis=1)); thr = max(np.percentile(rms, 95) * 0.06, 0.003)
    sil = rms < thr; keep = int(max_gap / 0.01); out, i, cut = [], 0, 0.0
    while i < n:
        j = i
        while j < n and sil[j] == sil[i]: j += 1
        seg = a[i * win:j * win]
        kk = int(line_gap / 0.01) if j - i > 45 else keep
        if sil[i] and j - i > kk and 0 < i and j < n:
            h = kk * win // 2; seg = np.concatenate([seg[:h], seg[-h:]]); cut += (j - i - kk) * 0.01
        out.append(seg); i = j
    b = np.concatenate(out + [a[n * win:]])
    if tempo > 1.001 and work:
        tmp, dst = os.path.join(work, 'vo_t0.wav'), os.path.join(work, 'vo_t1.wav')
        with wave.open(tmp, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(b, -1, 1) * 32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-filter:a', f'atempo={tempo:.3f}', '-ar', str(SR), '-ac', '1', dst], check=True); b = read_wav(dst)
    log(f'паузы короче на {cut:.1f} с, темп ×{tempo:.2f} → {len(b) / SR:.1f} с')
    return b


def tail_cut(a, le):
    # после последнего слова у Gemini бывает короткий резкий шум на всех частотах. Ищем первый «шумовой» кадр (ровный спектр, громко)
    # после конца последнего слова и режем перед ним; если шума нет — через 0,22 с после слова
    win = int(0.02 * SR); i0 = max(0, int((le - 0.06) * SR)); i1 = min(len(a), int((le + 0.6) * SR)); peak = np.abs(a).max() or 1
    for i in range(i0, i1 - win, win // 2):
        f = a[i:i + win]; e = np.sqrt(np.mean(f ** 2))
        if e < peak * 0.03: continue
        sp = np.abs(np.fft.rfft(f * np.hanning(win))) + 1e-9; flat = np.exp(np.mean(np.log(sp))) / np.mean(sp)
        if flat > 0.35 and i / SR > le - 0.02: return max(le + 0.02, i / SR - 0.01)
    return min(len(a) / SR, le + 0.22)


def tts_gemini_whole(lines, lang, path, avoid=()):
    import base64
    # Ключи для озвучки: лимит бесплатного Gemini считается на проект Google — второй ключ (другой проект) даёт ещё один дневной лимит.
    # Модель и голос те же, поэтому голос в ролике не меняется. Дневной лимит кончился — сразу следующий ключ, без ожидания.
    keys = [k for k in [os.environ.get('GEMINI_TTS_KEY'), os.environ.get('GEMINI_SCRIPT_KEY'), os.environ.get('GEMINI_TTS_KEY2')] if k]
    keys = list(dict.fromkeys(keys)); dead = getattr(tts_gemini_whole, 'dead', set()); tts_gemini_whole.dead = dead
    voice = os.environ.get('GEMINI_VOICE_' + lang.upper()) or os.environ.get('GEMINI_VOICE') or VOICE_DEFAULT[lang]; errs = []
    text = '\n'.join(lines)
    first = os.environ.get('GEMINI_TTS_MODEL_' + lang.upper()) or MODEL_DEFAULT.get(lang)
    # один и тот же голос во всех роликах: другие модели звучат иначе, поэтому запасные — только если закреплённой модели нет
    models = [first] if first else TTS_MODELS[:1]
    for m, ki in [(m, ki) for m in models for ki in range(len(keys))]:
        key = keys[ki]
        if (m, ki) in dead: continue
        noinst = False
        for attempt in range(6):
            try:
                body = {'contents': [{'role': 'user', 'parts': [{'text': text}]}],
                        'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice}}}}}
                if not noinst: body['systemInstruction'] = {'parts': [{'text': STYLE[lang]}]}  # манера речи — инструкцией, а не текстом для чтения
                req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}', data=json.dumps(body).encode(), headers={'content-type': 'application/json'})
                with urllib.request.urlopen(req, timeout=240) as r: j = json.load(r)
                part = next(p for p in j['candidates'][0]['content']['parts'] if p.get('inlineData'))
                mime, raw = part['inlineData'].get('mimeType', ''), base64.b64decode(part['inlineData']['data'])
                rate = int((re.search(r'rate=(\d+)', mime) or [0, 24000])[1])
                a = np.frombuffer(raw, '<i2').astype(float) / 32768
                a = np.interp(np.arange(int(len(a) * SR / rate)) / SR, np.arange(len(a)) / rate, a)
                with wave.open(path, 'wb') as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype('<i2').tobytes())
                log(f'голос Gemini {m} · {voice} · {len(a) / SR:.1f} с'); tts_gemini_whole.last_model = m; return
            except urllib.error.HTTPError as e:
                body_ = e.read()[:2000]; errs.append(f'{m} (ключ {ki + 1}): HTTP {e.code} {body_[:120]!r}'.split('\\n')[0])
                if e.code == 400 and not noinst: noinst = True; continue  # модель без системной инструкции — повтор без неё
                if e.code in (400, 403, 404): break
                if e.code == 429 and b'PerDay' in body_:  # дневной лимит этого проекта кончился — ждать бесполезно, берём следующий ключ
                    dead.add((m, ki)); log(f'озвучка: дневной лимит {m} на ключе {ki + 1} исчерпан' + (' — беру следующий ключ' if ki + 1 < len(keys) else '')); break
                time.sleep(min(90, 15 * (attempt + 1)) if e.code == 429 else min(60, 10 * (attempt + 1)))
            except Exception as e:
                errs.append(f'{m}: {e}'); time.sleep(3)
    raise RuntimeError('Gemini TTS: ' + ' | '.join(errs[-4:]))


_WH = None


def whisper_words(path, lang):
    global _WH
    from faster_whisper import WhisperModel
    if _WH is None: _WH = WhisperModel(os.environ.get('WHISPER_MODEL') or 'small', device='cpu', compute_type='int8')
    a = read_wav(path); a16 = np.interp(np.arange(int(len(a) * 16000 / SR)) / 16000, np.arange(len(a)) / SR, a).astype(np.float32)  # без PyAV
    segs, _ = _WH.transcribe(a16, language=lang, word_timestamps=True, vad_filter=False, beam_size=1)
    ws = [[w.word.strip(), w.start, w.end] for sg in segs for w in (sg.words or []) if w.word.strip()]
    whisper_words.last_end = ws[-1][2] if ws else None
    return [[w, st] for w, st, _ in ws]


def align_text(tokens, heard, total):
    # слова сценария ↔ слова, которые распознал Whisper: совпавшие получают точное время, остальные — между соседями
    import difflib
    A, B = [norm(t) for t in tokens], [norm(w) for w, _ in heard]
    times = [None] * len(tokens)
    for blk in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
        for k in range(blk.size): times[blk.a + k] = heard[blk.b + k][1]
    known = [(i, t) for i, t in enumerate(times) if t is not None]
    if not known: return [k * total / max(1, len(tokens)) for k in range(len(tokens))]
    for i in range(len(tokens)):
        if times[i] is not None: continue
        prev = max((k for k in known if k[0] < i), default=None, key=lambda k: k[0]); nxt = min((k for k in known if k[0] > i), default=None, key=lambda k: k[0])
        if prev and nxt: times[i] = prev[1] + (nxt[1] - prev[1]) * (i - prev[0]) / (nxt[0] - prev[0])
        elif prev: times[i] = min(total - 0.2, prev[1] + 0.3 * (i - prev[0]))
        else: times[i] = max(0.0, nxt[1] - 0.3 * (nxt[0] - i))
    for i in range(1, len(times)): times[i] = max(times[i], times[i - 1] + 0.05)
    return times


# ---------- Озвучка Azure: каждая сцена отдельно, время каждого слова ----------
def tts(text, lang, path):
    if os.environ.get('ELEVENLABS_API_KEY'): return tts_eleven(text, lang, path)
    import azure.cognitiveservices.speech as speechsdk
    cfg = speechsdk.SpeechConfig(subscription=os.environ['AZURE_SPEECH_KEY'], region=os.environ['AZURE_SPEECH_REGION'])
    cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Riff48Khz16BitMonoPcm)
    cfg.set_property(speechsdk.PropertyId.SpeechServiceResponse_RequestWordBoundary, 'true')
    synth = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)  # звук забираем из ответа и пишем сами
    words = []

    def wb(e):
        if str(e.boundary_type).endswith('Word'): words.append([e.text, e.audio_offset / 1e7])
    synth.synthesis_word_boundary.connect(wb)
    loc = {'ru': 'ru-RU', 'en': 'en-US', 'uz': 'uz-UZ'}[lang]
    esc = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    ssml = f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{loc}"><voice name="{VOICES[lang]}"><prosody rate="{RATE}">{esc}</prosody></voice></speak>'
    r = synth.speak_ssml_async(ssml).get()
    if r.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        det = speechsdk.SpeechSynthesisCancellationDetails(r) if r.reason == speechsdk.ResultReason.Canceled else None
        raise RuntimeError(f'Azure: {r.reason} {det.error_details if det else ""}')
    open(path, 'wb').write(r.audio_data)
    return words


def read_wav(path):
    w = wave.open(path); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768
    if w.getnchannels() == 2: a = a.reshape(-1, 2).mean(1)
    if w.getframerate() != SR: a = np.interp(np.arange(int(len(a) * SR / w.getframerate())) / SR, np.arange(len(a)) / w.getframerate(), a)
    return a


def trim(a, pre=0.18, post=0.12):
    # тишина в начале и в конце — убираем, но с запасом: тихие первые звуки («с», «ф», «х», «п») не должны срезаться
    if not len(a): return a, 0.0
    pk = float(np.abs(a).max())
    if pk <= 0: return a, 0.0
    env = np.convolve(np.abs(a), np.ones(240) / 240, 'same')  # огибающая 5 мс
    idx = np.where(env > max(0.003, pk * 0.02))[0]
    if not len(idx): return a, 0.0
    i0 = max(0, idx[0] - int(pre * SR)); i1 = min(len(a), idx[-1] + int(post * SR))
    b = a[i0:i1].copy(); n = min(len(b), int(0.01 * SR)); b[:n] *= np.linspace(0, 1, n)  # мягкое начало только по тишине перед речью
    return b, i0 / SR


norm = lambda s: re.sub(r'[^\w%$]+', '', s.lower().replace('ё', 'е'))


def safe_cut(a, first, heard):
    # Модель иногда читает лишнее перед текстом. Режем, только если Whisper услышал слова раньше первого слова сценария
    # и между ними есть тишина; режем в самой тихой точке, а не «за 0,12 с до слова» (так раньше срезался первый слог).
    if first < 0.6 or not any(st < first - 0.4 for _, st in heard): return 0.0
    lo, hi = int(max(0.0, first - 0.9) * SR), int(max(0.0, first - 0.08) * SR)
    seg_ = a[lo:hi]
    if len(seg_) < 1200: return 0.0
    e = np.sqrt(np.convolve(seg_ ** 2, np.ones(960) / 960, 'valid')); k = int(np.argmin(e))
    speech = a[int(first * SR):int((first + 1.5) * SR)]
    if not len(speech) or e[k] > 0.25 * float(np.sqrt(np.mean(speech ** 2)) + 1e-9): return 0.0  # тишины нет — не трогаем
    return (lo + k + 480) / SR


# ---------- Голос Gemini → сцены (13.12) ----------
# Раньше границы сцен и время слов брались из распознавания речи (Whisper) по всему ролику. На узбекском оно почти не работает,
# и из-за ошибок: субтитры расходились с голосом, сцены переключались невпопад (одна картинка висела, потом несколько пролетали),
# а «лишняя речь в начале» вырезалась по ошибочному времени вместе с началом настоящей фразы.
# Теперь: границы сцен — по паузам в самом звуке (модель делает паузу между строками), ближайшим к ожидаемым местам;
# время слов внутри сцены — распознаванием только для ru/en (WHISPER_LANGS), для остальных — по длине слов.
WHISPER_LANGS = set((os.environ.get('WHISPER_LANGS') or 'ru,en').split(','))


def word_weight(w):
    # «вес» слова ≈ сколько времени его произносить: цифры и знаки читаются длинно («12%» — «двенадцать процентов»)
    n = sum(3 if ch.isdigit() else 6 if ch in '%$€₽' else 1 for ch in re.sub(r'[^\w%$€₽]', '', w))
    return max(1, n) + 1.5


def _rms10(a):
    win = int(0.01 * SR); n = len(a) // win
    return np.sqrt(np.mean(a[:n * win].reshape(n, win) ** 2, axis=1)) if n else np.zeros(0)


def silences(a, min_len=0.16):
    # паузы внутри речи: [(середина, длина)] в секундах
    rms = _rms10(a)
    if not len(rms): return []
    thr = max(float(np.percentile(rms, 95)) * 0.06, 0.003); sil = rms < thr; out, i, n = [], 0, len(sil)
    while i < n:
        j = i
        while j < n and sil[j] == sil[i]: j += 1
        if sil[i] and i > 0 and j < n and (j - i) * 0.01 >= min_len: out.append(((i + j) / 2 * 0.01, (j - i) * 0.01))
        i = j
    return out


def pick_bounds(cands, expected, total):
    # выбираем по одной паузе на каждую границу сцены, по порядку: ближе к ожидаемому месту и подлиннее
    E, C = len(expected), len(cands)
    if not E: return []
    if C < E: return None
    sc = max(0.6, total / (E + 1) * 0.35); INF = float('inf')
    cost = [[((cands[c][0] - expected[i]) / sc) ** 2 - 0.8 * min(cands[c][1], 0.6) for c in range(C)] for i in range(E)]
    dp = [[INF] * C for _ in range(E)]; back = [[-1] * C for _ in range(E)]
    dp[0] = cost[0][:]
    for i in range(1, E):
        best, bi = INF, -1
        for c in range(C):
            if c > 0 and dp[i - 1][c - 1] < best: best, bi = dp[i - 1][c - 1], c - 1
            if bi >= 0 and best < INF: dp[i][c] = best + cost[i][c]; back[i][c] = bi
    c = min(range(C), key=lambda k: dp[E - 1][k])
    if dp[E - 1][c] == INF: return None
    res = [c]
    for i in range(E - 1, 0, -1): c = back[i][c]; res.append(c)
    return [cands[k][0] for k in reversed(res)]


def speech_end(a):
    # конец речи по звуку (без распознавания): последний громкий кадр, похожий на речь, а не на ровный шум
    win = int(0.02 * SR); peak = float(np.abs(a).max()) or 1.0
    for i in range(len(a) - win, 0, -win // 2):
        f = a[i:i + win]
        if np.sqrt(np.mean(f ** 2)) < peak * 0.03: continue
        sp = np.abs(np.fft.rfft(f * np.hanning(win))) + 1e-9
        if np.exp(np.mean(np.log(sp))) / np.mean(sp) < 0.35: return (i + win) / SR
    return len(a) / SR


def _wav(path, arr):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(arr, -1, 1) * 32767).astype('<i2').tobytes())


def _prop_times(ws, dur, lead=0.08, tail=0.08):
    # время слов по их «весу» внутри куска речи
    wt = [word_weight(w) for w in ws]; tot = sum(wt) or 1; acc, out, span = 0.0, [], max(0.2, dur - lead - tail)
    for x_ in wt: out.append(lead + span * acc / tot); acc += x_
    return out


def voice_gemini(says, L, work):
    """Голос всего ролика одним куском (одна интонация, один голос) → куски по сценам.
    Возвращает (звук, [(слово, время, номер сцены)], длительность речи)."""
    p = os.path.join(work, 'vo_all.wav')
    idx = [i for i, sy in enumerate(says) if words_of(sy)]  # сцены без текста не озвучиваем (у них нет и границы в звуке)
    says = [says[i] for i in idx]; wsay = [words_of(sy) for sy in says]; toks = [w for ws in wsay for w in ws]
    if not toks: raise RuntimeError('нет текста для озвучки')
    use_wh = L in WHISPER_LANGS; W_ = sum(word_weight(w) for w in toks); exp_dur = W_ / 15.0
    heard = []
    for att in range(3):
        tts_gemini_whole(says, L, p); a0 = read_wav(p)
        # голос иногда обрывается на середине (модель прочитала половину) или добавляет лишнее: проверяем и переозвучиваем
        if use_wh:
            heard = whisper_words(p, L); ok_ = len(heard) >= len(toks) * 0.82
        else:
            d_ = speech_end(a0); ok_ = 0.5 * exp_dur <= d_ <= 2.2 * exp_dur
        if ok_: break
        log(f'озвучка {L} неполная или с лишним (попытка {att + 1}) — переозвучиваю тем же голосом'); time.sleep(5)
    else: raise RuntimeError('озвучка неполная после 3 попыток')
    a, off = trim(a0)
    # конец речи: ru/en — по распознаванию, остальные — по звуку; шум/«жужжание» после речи обрезаем
    le = (getattr(whisper_words, 'last_end', None) - off) if use_wh and getattr(whisper_words, 'last_end', None) else speech_end(a)
    end = tail_cut(a, le)
    if end < len(a) / SR: a = a[:int(end * SR)].copy(); log(f'хвост после речи обрезан на {end:.2f} с')
    nf = int(0.06 * SR); a[-nf:] *= np.linspace(1, 0, nf)
    # лишняя речь перед текстом (модель прочитала инструкцию) — только там, где распознаванию можно верить, и только по тишине
    tm = None
    if use_wh:
        heard = [[w, max(0.0, t_ - off)] for w, t_ in heard]
        tm = align_text(toks, heard, len(a) / SR)
        import difflib
        hit = sum(b.size for b in difflib.SequenceMatcher(None, [norm(t) for t in toks], [norm(w) for w, _ in heard], autojunk=False).get_matching_blocks())
        early = [w for w, st in heard if st < tm[0] - 0.4]
        cut = safe_cut(a, tm[0], heard) if len(early) >= 2 and hit >= len(toks) * 0.6 else 0.0
        if cut > 0:
            log(f'вырезаю {cut:.2f} с лишней речи в начале'); a = a[int(cut * SR):].copy(); n_ = int(0.01 * SR); a[:n_] *= np.linspace(0, 1, n_); tm = [max(0.0, x_ - cut) for x_ in tm]
        if hit < len(toks) * 0.5: tm = None  # распознавание не совпало с текстом — не опираемся на него
    # ожидаемые границы сцен: по распознаванию (ru/en) или по длине слов
    total = len(a) / SR; firsts = np.cumsum([0] + [len(ws) for ws in wsay])[:-1]
    if tm: expected = [tm[int(i)] - 0.12 for i in firsts[1:]]
    else:
        cw = np.cumsum([sum(word_weight(w) for w in ws) for ws in wsay]); t0, T = 0.18, max(0.5, total - 0.30)
        expected = [t0 + T * float(c) / float(cw[-1]) for c in cw[:-1]]
    bounds = pick_bounds(silences(a), expected, total) if len(says) > 1 else []
    if bounds is None:  # пауз меньше, чем сцен: режем в самом тихом месте около ожидаемой границы
        rms = _rms10(a); bounds = []
        for e in expected:
            i0, i1 = max(0, int((e - 0.4) / 0.01)), min(len(rms), int((e + 0.4) / 0.01)); bounds.append((i0 + int(np.argmin(rms[i0:i1]))) * 0.01 if i1 > i0 else e)
        log('паузы между сценами не нашлись — режу в самых тихих местах')
    log('границы сцен:', ', '.join(f'{b:.2f}' for b in bounds), '· ожидались:', ', '.join(f'{e:.2f}' for e in expected))
    # куски по сценам → тишина по краям убрана, паузы внутри укорочены → склеиваем с ровной паузой между сценами
    gap = float(os.environ.get('VOICE_LINE_GAP') or 0.5); max_gap = float(os.environ.get('VOICE_GAP') or 0.3)  # 13.12: без спешки — естественные паузы
    cuts = [0.0] + list(bounds) + [total]; parts, toks_out, t = [], [], 0.0
    for i in range(len(says)):
        sg = a[int(cuts[i] * SR):int(cuts[i + 1] * SR)]
        sg, _ = trim(sg, pre=0.06, post=0.06)
        if len(sg) > int(0.3 * SR): sg = tighten(sg, max_gap, 1.0, None, gap)
        d_ = len(sg) / SR
        if use_wh and wsay[i]:
            sp_ = os.path.join(work, f'vo_s{i}.wav'); _wav(sp_, sg)
            hw = whisper_words(sp_, L); tw = align_text(wsay[i], hw, d_) if hw else _prop_times(wsay[i], d_)
        else: tw = _prop_times(wsay[i], d_)
        toks_out += [(w, t + max(0.0, min(d_ - 0.05, tt)), idx[i]) for w, tt in zip(wsay[i], tw)]
        parts.append(sg); t += d_
        if i < len(says) - 1: parts.append(np.zeros(int(gap * SR))); t += gap
    a = np.concatenate(parts) if parts else a
    tempo = float(os.environ.get('VOICE_TEMPO') or 1.0)
    if len(a) / SR > 110: tempo = max(tempo, min(1.08, len(a) / SR / 105))  # только если совсем длинно; по времени ролик не ограничиваем
    if tempo > 1.001:
        tmp, dst = os.path.join(work, 'vo_t0.wav'), os.path.join(work, 'vo_t1.wav'); _wav(tmp, a)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-filter:a', f'atempo={tempo:.3f}', '-ar', str(SR), '-ac', '1', dst], check=True)
        a = read_wav(dst); toks_out = [(w, tt / tempo, k) for w, tt, k in toks_out]
    log(f'голос {L}: {len(a) / SR:.1f} с, сцен {len(says)}, темп ×{tempo:.2f}, время слов — {"распознавание" if use_wh else "по длине слов"}')
    return a, toks_out, len(a) / SR


def words_of(say):
    # слова фразы; «4 128», «220 000» — одно слово (группы цифр по три)
    out = []
    for w in say.split():
        if out and not re.search(r'\w', w): out[-1] += ' ' + w  # «—» к предыдущему слову
        elif out and re.fullmatch(r'\d{3}([.,]\d+)?[%$.,!?:;]*', w) and re.fullmatch(r'[$€]?\d{1,3}', out[-1]): out[-1] += ' ' + w
        else: out.append(w)
    return out


def align(say, words):
    # время слов от Azure + слова из текста с пунктуацией («золото,» «тонн.»). Число «220 000» Azure может прислать
    # словами («двести двадцать тысяч») — тогда в субтитрах остаются цифры с временем первого слова, лишние слова пропускаем.
    toks = say.split(); out = []; ti = 0; in_num = False
    for wd, t in words:
        nw = norm(wd)
        if not nw: continue
        while ti < len(toks) and not norm(toks[ti]):  # «—» и подобное — к предыдущему слову
            if out: out[-1][0] += ' ' + toks[ti]
            ti += 1
        if ti < len(toks):
            acc, j = '', ti
            while j < len(toks) and len(norm(acc)) < len(nw): acc = (acc + ' ' + toks[j]).strip(); j += 1
            if norm(acc) == nw: out.append([acc, t]); ti = j; in_num = False; continue
            if re.search(r'\d', toks[ti]):  # число цифрами в тексте, словами в озвучке
                j = ti + 1
                while j < len(toks) and re.fullmatch(r'[\d.,]+[%.,!?]*', toks[j]) and not re.search(r'[.!?]$', toks[j - 1]): j += 1
                out.append([' '.join(toks[ti:j]), t]); ti = j; in_num = True; continue
        if in_num: continue
        out.append([wd, t])
    return out


def chunks(words, keys):
    # субтитры кусками по 2–4 слова: разрыв после знака препинания, паузы или на 3-м слове
    keyset = {norm(k) for ks in keys for k in ks.split()} if keys else set()
    res, cur = [], []
    for i, (wd, t) in enumerate(words):
        cur.append([wd, round(t, 3)])
        nxt = words[i + 1][1] if i + 1 < len(words) else None
        brk = bool(re.search(r'[.,!?:;—…]$', wd)) or len(cur) >= 3 or (nxt is not None and nxt - t > 0.7)
        if len(cur) >= 4 or (brk and (len(cur) >= 2 or nxt is None or nxt - t > 0.5 or re.search(r'[.!?]$', wd))) or nxt is None:
            k = next((j for j, (w, _) in enumerate(cur) if norm(w) in keyset), None)
            if k is None: k = next((j for j, (w, _) in enumerate(cur) if re.search(r'\d', w)), -1)
            res.append({'w': cur, 'key': k}); cur = []
    return res


def _num_in(t):
    for k in ('title', 'say', 'kicker', 'label', 'sub'):
        m_ = re.search(r'(-?\d[\d  ]*(?:[.,]\d+)?)\s*%', str(t.get(k) or ''))
        if m_: return float(m_.group(1).replace(' ', '').replace(' ', '').replace(',', '.')), True
    for k in ('title', 'say'):
        m_ = re.search(r'\$?(\d[\d  ]*(?:[.,]\d+)?)', str(t.get(k) or ''))
        if m_: return float(m_.group(1).replace(' ', '').replace(' ', '').replace(',', '.')), False
    return None, False


def fix_scene(s, L):
    # модель иногда забывает данные сцены — достаём число из текста или превращаем в сцену-картинку, чтобы кадр не был пустым
    t = s[L]; ty = s['type']; v, pc = _num_in(t)
    if ty == 'percent':
        p_ = s.get('pct')
        if p_ is not None and 0 < p_ <= 1: s['pct'] = p_ * 100
        if not s.get('pct'):
            if v is not None and pc: s['pct'] = v
            else: s['type'] = 'hook'; s.setdefault('art', 'chart_up')
    elif ty == 'big' and s.get('value') is None:
        if v is not None: s['value'] = v; s.setdefault('decimals', 0 if float(v).is_integer() else 1); t.setdefault('suffix', '%' if pc else '')
        else: s['type'] = 'hook'; s.setdefault('art', 'chart_up')
    elif ty == 'compare' and (s.get('a_value') is None or s.get('b_value') is None): s['type'] = 'hook'; s.setdefault('art', 'chart_up')
    elif ty == 'bars' and not (s.get('values') and t.get('items')): s['type'] = 'hook'; s.setdefault('art', 'chart_up')
    elif ty == 'list' and not t.get('list'): s['type'] = 'hook'; s.setdefault('art', 'question')
    elif ty == 'line' and len(s.get('points') or []) < 3: s['type'] = 'chart' if load_data().get('bars') else 'hook'; s.setdefault('hours', 48)
    elif ty == 'ask':  # концовка — кодовое слово в комментарии, без вариантов ответа
        t['options'] = []; t['title'] = re.sub(r'[^A-Z0-9]', '', str(t.get('title') or '').upper()) or 'GOLD'
        t.setdefault('kicker', {'ru': 'Напиши в комментариях', 'en': 'Comment the word', 'uz': 'Izohga yozing'}[L]); t.setdefault('cta', {'ru': 'и я пришлю подробный разбор', 'en': 'and I’ll send you the full breakdown', 'uz': 'va men batafsil tahlilni yuboraman'}[L])
    if s['type'] == 'hook' and s.get('art') == 'chart_up' and load_data().get('bars'): s['type'] = 'chart'; s.setdefault('hours', 48)


PHOTOS = {}


def commons_photo(q, work):
    if q in PHOTOS: return PHOTOS[q]
    try:
        u = 'https://commons.wikimedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': f'filetype:bitmap {q}', 'gsrnamespace': 6, 'gsrlimit': 15,
                                                                               'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size', 'iiurlwidth': 1400})
        with urllib.request.urlopen(urllib.request.Request(u, headers={'user-agent': 'TRAI-video/1.0 (trai-agent.com)'}), timeout=30) as r: pages = (json.load(r).get('query') or {}).get('pages') or {}
        for pg in sorted(pages.values(), key=lambda p_: p_.get('index', 99)):
            ii = (pg.get('imageinfo') or [{}])[0]; md = ii.get('extmetadata') or {}
            lic = (md.get('LicenseShortName') or {}).get('value', ''); desc = re.sub('<[^>]+>', '', (md.get('ImageDescription') or {}).get('value', '')).lower()
            if not re.search(r'cc0|public domain|cc by', lic, re.I) or re.search(r'portrait|headshot|selfie', desc) or ii.get('width', 0) < 900: continue
            path = os.path.join(work, 'ph_' + re.sub(r'\W+', '_', q)[:30] + '.jpg')
            with urllib.request.urlopen(urllib.request.Request(ii['thumburl'], headers={'user-agent': 'TRAI-video/1.0 (trai-agent.com)'}), timeout=60) as r: open(path, 'wb').write(r.read())
            artist = re.sub('<[^>]+>', '', (md.get('Artist') or {}).get('value', '')).strip()[:40]
            PHOTOS[q] = {'src': 'file://' + path, 'credit': f'Фото: {artist + " / " if artist else ""}Wikimedia Commons, {lic}'}
            return PHOTOS[q]
    except Exception as e: log('фото:', q, e)
    PHOTOS[q] = None; return None


def scene_data(s, L, work=None):
    fix_scene(s, L)
    if s['type'] == 'photo':
        ph = commons_photo(s.get('photo_query') or 'gold bars', work or OUTDIR) if s.get('photo_query') or True else None
        if ph: s['_photo'] = ph
        else: s['type'] = 'chart' if load_data().get('bars') else 'hook'; s.setdefault('art', 'ingots'); s.setdefault('hours', 48)
    t = s[L]; d = {k: v for k, v in t.items() if k not in ('say', 'keys', 'items', 'list', 'a_label', 'a_display', 'b_label', 'b_display', 'calendar')}
    d['type'] = s['type']
    for k in ('art', 'kind', 'value', 'decimals', 'pct', 'points', 'mark'):
        if s.get(k) is not None: d[k] = s[k]
    if s['type'] == 'compare':
        d['a'] = {'label': t.get('a_label', ''), 'display': t.get('a_display', ''), 'value': s.get('a_value', 1)}
        d['b'] = {'label': t.get('b_label', ''), 'display': t.get('b_display', ''), 'value': s.get('b_value', 1)}
    if s['type'] == 'bars':
        vals = s.get('values') or []
        d['items'] = [{'label': it.get('label', ''), 'display': it.get('display', ''), 'value': vals[i] if i < len(vals) else 0} for i, it in enumerate(t.get('items') or [])]
    if s['type'] == 'list': d['items'] = t.get('list') or []
    if s['type'] == 'hook': d['label'] = t.get('calendar', '')
    if s['type'] == 'ask': d['options'] = t.get('options') or []
    if s['type'] == 'photo': d['img'] = s['_photo']['src']; d['credit'] = s['_photo']['credit'].replace('Фото:', {'ru': 'Фото:', 'en': 'Photo:', 'uz': 'Foto:'}[L])
    if s['type'] == 'chart':
        bars = (load_data().get('bars') or [])[-max(12, min(160, int(s.get('hours') or 48))):]
        d['bars'] = [[round(b[1], 2), round(b[2], 2), round(b[3], 2), round(b[4], 2)] for b in bars]
        lv, tn, lb = s.get('levels') or [], s.get('tones') or [], t.get('level_labels') or []
        d['levels'] = [{'price': v, 'tone': tn[i] if i < len(tn) else 'gold', 'label': lb[i] if i < len(lb) else ''} for i, v in enumerate(lv[:4])]
        if s.get('zone') and len(s['zone']) == 2: d['zone'] = {'lo': min(s['zone']), 'hi': max(s['zone']), 'label': t.get('zone_label', '')}
        d['dir'] = s.get('dir') or 'none'
        if not d['bars']: d['type'] = 'big'  # свечей нет — хотя бы крупное число
    if s['type'] in ('gamma3d', 'walls'):
        D = load_data(); g, gh = D.get('gamma') or {}, D.get('gamma_hist') or {}
        if s['type'] == 'gamma3d' and gh.get('z'): d['g'] = {'z': gh['z'][-72:], 'prices': gh['prices'], 'price': gh.get('price') or g.get('xau')}
        elif s['type'] == 'walls' and g.get('strikes'): d['g'] = {'strikes': g['strikes'], 'price': g.get('xau'), 'call_wall': g.get('call_wall'), 'put_wall': g.get('put_wall')}; d['labels'] = {'call': t.get('call_label') or '', 'put': t.get('put_label') or ''}
        else: d['type'] = 'big' if s.get('value') is not None else 'list'
    return d


# ================= Истории рынка (v2): любой рынок за неделю, история с началом и концом, сцены scene2.html =================
CATS = {'crypto': 'криптовалюты (биткоин, эфир, крипто-компании, биржевые фонды на крипту)',
        'stocks': 'акции компаний (резкие движения из-за отчётов, скандалов, сделок, смены CEO, ИИ, судов)',
        'commodities': 'сырьё (нефть, газ, серебро, медь, золото, зерно)',
        'macro': 'большие решения для всех (ставка ФРС, рекордная инфляция, рецессия, крупнейшие индексы S&P 500 и Nasdaq на рекордах или в обвале)'}
CAT_ORDER = ['stocks', 'crypto', 'commodities', 'stocks', 'crypto', 'macro', 'commodities']
TOPIC_RULES = ('ТЕМА ДЛЯ МИЛЛИОНОВ — ролик должен попасть в рекомендации, поэтому история должна быть интересна обычному человеку в любой стране, не только трейдеру:\n'
               '- герои — то, что знают все: биткоин, золото, нефть и бензин, Nvidia, Apple, Tesla, Microsoft, Google, Amazon, Meta, Netflix, крупнейшие банки, ФРС, '
               'деньги и решения известных людей (Илон Маск, Уоррен Баффет, Дженсен Хуанг) — только со ссылкой на издания;\n'
               '- крючок — большие понятные числа и рекорды («потеряла 500 миллиардов за день», «впервые в истории», «дороже всех компаний мира»), неожиданный поворот;\n'
               '- НЕ подходят: то, что понятно только профи — индекс доллара DXY, валютные пары, доходности облигаций, фьючерсы на зерно и газ, малые и местные компании, '
               'технические детали рынка. Если подходящей громкой истории нет — возьми самую громкую про золото, биткоин или крупнейшие компании мира.\n')


def story_brief():
    # заголовки за неделю — подсказка, о чём сейчас говорит рынок (сами факты модель берёт из поиска Google)
    out = []
    for q, hl in (('stock plunges OR soars OR tumbles when:7d', 'en-US&gl=US&ceid=US:en'), ('shares CEO OR earnings OR lawsuit when:7d', 'en-US&gl=US&ceid=US:en'),
                  ('bitcoin OR crypto OR ether when:7d', 'en-US&gl=US&ceid=US:en'), ('oil OR silver OR copper OR gold prices when:7d', 'en-US&gl=US&ceid=US:en'),
                  ('Fed OR inflation OR "jobs report" OR treasury yields when:7d', 'en-US&gl=US&ceid=US:en'), ('акции рухнули OR взлетели when:7d', 'ru&gl=RU&ceid=RU:ru')):
        items = rss('https://news.google.com/rss/search?q=' + urllib.parse.quote(q) + '&hl=' + hl, 12)
        if items: out.append(f'— Google News «{q}»:\n' + '\n'.join(items))
    return '\n\n'.join(out)


def news_rss(url, n=15):
    # RSS новостей с кратким описанием и изданием (Bing News, Yahoo Finance, Google News)
    import xml.etree.ElementTree as ET, html as H
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r: root = ET.fromstring(r.read())
    except Exception as e: log('новости:', url[:80], e); return []
    out = []
    for it in root.iter('item'):
        g = lambda tag: next((c.text or '' for c in it if c.tag.split('}')[-1] == tag), '')
        desc = re.sub(r'\s+', ' ', H.unescape(re.sub('<[^>]+>', ' ', g('description')))).strip()
        src = g('Source') or g('source') or re.sub(r'^https?://(www\.)?([^/]+).*', r'\2', g('link'))
        out.append({'title': H.unescape(g('title')).strip(), 'desc': desc[:400], 'date': g('pubDate')[:16], 'src': src.strip()})
        if len(out) >= n: break
    return out


def bing_news(q, n=15): return news_rss('https://www.bing.com/news/search?' + urllib.parse.urlencode({'q': q, 'format': 'rss', 'setlang': 'en-US', 'qft': 'interval="8"'}), n)


def fmt_items(items):
    seen, out = set(), []
    for x in items:
        k = x['title'][:70].lower()
        if k in seen: continue
        seen.add(k); out.append(f"[{x['date']}] {x['src']}: {x['title']}" + (f" — {x['desc']}" if x['desc'] and x['desc'][:40] not in x['title'] else ''))
    return '\n'.join(out)


def tavily(q, n=8):
    tk = os.environ.get('TAVILY_API_KEY')
    if not tk: return []
    try:
        req = urllib.request.Request('https://api.tavily.com/search', data=json.dumps({'api_key': tk, 'query': q, 'topic': 'news', 'days': 7, 'max_results': n}).encode(), headers={'content-type': 'application/json'})
        with urllib.request.urlopen(req, timeout=40) as r: res = json.load(r).get('results', [])
        return [{'title': x.get('title', ''), 'desc': (x.get('content') or '')[:700], 'date': (x.get('published_date') or '')[:16], 'src': re.sub(r'^https?://(www\.)?([^/]+).*', r'\2', x.get('url', ''))} for x in res]
    except Exception as e: log('Tavily:', e); return []


RESEARCH_FMT = ('Ответь по-русски строго по пунктам:\n'
                '1) КАТЕГОРИЯ: одно слово из списка (crypto, stocks, commodities, macro, fx)\n'
                '2) АКТИВ: название и тикер Yahoo Finance (например NVDA, TSLA, BTC-USD, ETH-USD, CL=F, BZ=F, GC=F, SI=F, HG=F, EURUSD=X, JPY=X, ^GSPC, ^IXIC, DX-Y.NYB); '
                'до 3 связанных тикеров, если они помогают истории\n'
                '3) ИСТОРИЯ: заголовок одной строкой\n'
                '4) ДАТЫ: дата главного события (ГГГГ-ММ-ДД) и других важных моментов\n'
                '5) ФАКТЫ: 8–12 фактов с точными цифрами (цены, проценты, суммы) и датами; у каждого — издание-источник\n'
                '6) ЦЕПОЧКА: почему это случилось — 2–4 звена «причина → следствие», только из фактов\n'
                '7) ПОВОРОТ: неочевидная деталь, которую большинство упускает (подтверждённая фактами)\n'
                '8) ЧТО ДАЛЬШЕ: ближайшие даты, события и уровни цены, за которыми следит рынок\n'
                'Правила: только проверенные факты из источников; о людях и компаниях — только то, что сообщили издания, с указанием издания; '
                'никого не называй виновным; если цифру не нашёл — не пиши её.')


def price_facts(sym):
    # реальные цены закрытия за месяц — модель берёт цифры отсюда, а не из памяти
    qq = quotes(sym, '1mo', '1d') if sym else None
    if not qq: return ''
    b = qq['bars'][-22:]; d = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%d')
    hi = max(b, key=lambda x: x[2]); lo = min(b, key=lambda x: x[3])
    return (f'Цены {sym} (дневные свечи, {qq["src"]}): ' + '; '.join(f'{d(x[0])} закрытие {x[4]:.2f}' for x in b[-12:]) +
            f'. Максимум месяца {hi[2]:.2f} ({d(hi[0])}), минимум {lo[3]:.2f} ({d(lo[0])}), изменение за месяц {(b[-1][4] / b[0][1] - 1) * 100:+.1f}%.')


def research_story(hist, avoid_cats):
    today = datetime.date.today().isoformat()
    recent = [f"{h.get('topic')} [{h.get('asset', '')}]" for h in hist[-30:]]
    cats = [c for c in CATS if c not in avoid_cats] or list(CATS)
    ask = (f'Сегодня {today}. Выбери ОДНУ самую обсуждаемую историю на финансовых рынках за последние 7 дней для короткого вертикального ролика (45 секунд). '
           'Нужна история с сильным крючком, точными цифрами и понятной цепочкой «что случилось → почему → что дальше»: резкий обвал или взлёт акции '
           '(отчёт, скандал, смена CEO, сделка, суд), движение биткоина или крипто-компаний, нефть, серебро, решения ФРС, инфляция, валюты.\n'
           + TOPIC_RULES +
           f'Категория — одна из: {"; ".join(f"{c} — {CATS[c]}" for c in cats)}.\n'
           f'Не повторяй истории и активы прошлых роликов: {"; ".join(recent) or "—"}.\n\n')
    heads = story_brief(); apin = api_news()
    if apin: heads = 'ПРОВЕРЕННЫЕ НОВОСТИ (Finnhub, Marketaux — дата, издание, заголовок):\n' + fmt_items(apin)[:9000] + '\n\n' + heads
    # 1) Gemini с поиском Google (если ключ это позволяет)
    body = {'contents': [{'role': 'user', 'parts': [{'text': ask + 'Факты проверь поиском Google. Заголовки недели для ориентира:\n' + (heads or '(нет)') + '\n\n' + RESEARCH_FMT}]}],
            'tools': [{'google_search': {}}], 'generationConfig': {'temperature': 0.8, 'maxOutputTokens': 8000}}
    try:
        txt, cand, model = gemini(body, models=MODELS[:2], tries=2)
        src = []
        for ch in ((cand.get('groundingMetadata') or {}).get('groundingChunks') or []):
            w = ch.get('web') or {}
            if w.get('title') and w.get('title') not in src: src.append(w['title'])
        if src:
            m = re.search(r'КАТЕГОРИЯ:\s*\**\s*([a-z]+)', txt)
            return txt, src[:8], model, (m.group(1) if m and m.group(1) in CATS else '')
        log('поиск Google не дал источников — беру новости RSS')
    except Exception as e: log('поиск Google недоступен ключу:', str(e)[:200])
    # 2) Без поиска Google: выбор истории по свежим заголовкам с описаниями, затем факты только из найденных заметок и реальных котировок
    pool = []
    for q in ('Nvidia stock', 'Tesla stock', 'Apple stock', 'biggest stock drop', 'stock record high', 'bitcoin price', 'crypto market', 'gold price record', 'oil prices gasoline', 'Federal Reserve rates', 'Elon Musk Tesla shares', 'Warren Buffett Berkshire'):
        pool += bing_news(q, 8)
    pool += apin; pool_txt = fmt_items(pool)
    pick_body = {'contents': [{'role': 'user', 'parts': [{'text': ask + 'Выбирай ТОЛЬКО из этих заметок последней недели (дата, издание, заголовок — описание):\n' + pool_txt + '\n\nЗаголовки Google News:\n' + (heads or '(нет)') +
                 '\n\nОтветь JSON: {"category": "...", "asset": "тикер Yahoo", "query": "короткий поисковый запрос по-английски об этой истории", "headline": "заголовок по-русски"}'}]}],
                 'generationConfig': {'temperature': 0.7, 'responseMimeType': 'application/json'}}
    pk, _, _ = gemini(pick_body); pk = json.loads(pk.strip().removeprefix('```json').removeprefix('```').removesuffix('```'))
    if isinstance(pk, list): pk = pk[0]
    q, asset = pk.get('query') or pk.get('headline'), (pk.get('asset') or '').strip()
    log('история по заголовкам:', pk)
    notes = bing_news(q, 20) + news_rss('https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q + ' when:7d', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'}), 12) + tavily(q)
    if asset and not asset.startswith('^') and '=' not in asset: notes += news_rss(f'https://feeds.finance.yahoo.com/rss/2.0/headline?s={urllib.parse.quote(asset)}&region=US&lang=en-US', 12)
    if len(notes) < 4: raise RuntimeError('мало свежих заметок по истории — ролик не делаю, чтобы не выдумывать факты')
    pf = price_facts(asset)
    body2 = {'contents': [{'role': 'user', 'parts': [{'text': f'Сегодня {today}. История: {pk.get("headline")} ({asset}).\n'
             'Ниже — ВСЕ, что известно: свежие заметки (дата, издание, заголовок — описание) и реальные котировки. Используй ТОЛЬКО эти данные: '
             'каждый факт — из заметки, с названием издания; цены — только из котировок. Чего нет в заметках — не пиши, не дополняй по памяти.\n\n'
             'ЗАМЕТКИ:\n' + fmt_items(notes) + '\n\nКОТИРОВКИ:\n' + (pf or '(нет)') + '\n\n' + RESEARCH_FMT}]}],
             'generationConfig': {'temperature': 0.4, 'maxOutputTokens': 8000}}
    txt, _, model = gemini(body2)
    src = list(dict.fromkeys(x['src'] for x in notes if x['src']))[:8]
    cat = pk.get('category') if pk.get('category') in CATS else ''
    return txt, src, model + ' (по свежим новостям Bing/Google/Yahoo)', cat


TONE = {'type': 'STRING', 'enum': ['up', 'down', 'gold', 'blue']}
NUM = {'type': 'NUMBER'}
LT2 = {'type': 'OBJECT', 'properties': {
    'say': TXT(), 'kicker': TXT(), 'title': TXT(), 'accent': TXT(), 'label': TXT(), 'prefix': TXT(), 'suffix': TXT(), 'source': TXT(), 'mark_label': TXT(),
    'badge': TXT(), 'a_label': TXT(), 'a_display': TXT(), 'b_label': TXT(), 'b_display': TXT(), 'date': TXT(), 'text': TXT(), 'highlight': TXT(), 'cta': TXT(),
    'level_labels': {'type': 'ARRAY', 'items': TXT()}, 'names': {'type': 'ARRAY', 'items': TXT()}, 'list': {'type': 'ARRAY', 'items': TXT()},
    'items': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {'label': TXT(), 'sub': TXT(), 'display': TXT(), 'date': TXT()}}},
    'beats': {'type': 'ARRAY', 'items': TXT()}, 'keys': {'type': 'ARRAY', 'items': TXT()}},
    'required': ['say', 'beats']}
SCHEMA2 = {'type': 'OBJECT', 'required': ['topic', 'category', 'asset', 'scenes', 'post'], 'properties': {
    'topic': TXT(), 'category': {'type': 'STRING', 'enum': list(CATS)}, 'asset': TXT(),
    'post': {'type': 'OBJECT', 'properties': {l: {'type': 'OBJECT', 'properties': {'caption': TXT(), 'hashtags': TXT()}} for l in LANGS_ALL}},
    'scenes': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'required': ['type', 'ru', 'en', 'uz'], 'properties': {
        'type': {'type': 'STRING', 'enum': ['hook', 'candles', 'headline', 'chain', 'counter', 'versus', 'grid', 'ring', 'bars', 'timeline', 'ticker', 'checklist', 'cta']},
        'symbol': TXT(), 'range': {'type': 'STRING', 'enum': ['5d', '1mo', '3mo', '6mo', '1y']}, 'interval': {'type': 'STRING', 'enum': ['1h', '1d', '1wk']},
        'mark_date': TXT(), 'levels': {'type': 'ARRAY', 'items': NUM}, 'level_tones': {'type': 'ARRAY', 'items': TONE},
        'value': NUM, 'from': NUM, 'decimals': {'type': 'INTEGER'}, 'tone': TONE, 'dir': {'type': 'STRING', 'enum': ['up', 'down', 'none']},
        'a_value': NUM, 'b_value': NUM, 'a_tone': TONE, 'b_tone': TONE, 'total': {'type': 'INTEGER'}, 'count': {'type': 'INTEGER'}, 'pct': NUM,
        'values': {'type': 'ARRAY', 'items': NUM}, 'symbols': {'type': 'ARRAY', 'items': TXT()}, 'source_name': TXT(), 'ref_value': NUM,
        'ru': LT2, 'en': LT2, 'uz': LT2}}}}}

RULES2 = '''Ты сценарист и режиссёр коротких вертикальных роликов (Shorts, Reels, TikTok) аккаунта TRAI о рынках.
Стиль — строгий, «данные на экране»: тёмный фон, настоящие графики, крупные числа, без персонажей. Каждый ролик — законченная ИСТОРИЯ с началом и концом.

СТРУКТУРА (10–12 сцен, 60–80 секунд — диктор рассказывает спокойно, с интригой; главное — чтобы досмотрели):
1. hook — крючок за 2–3 секунды: самое сильное число или факт. Утверждение, от которого хочется досмотреть (не «знаете ли вы»).
2. Что случилось — candles (настоящий график актива с отметкой события) и/или headline (новость: издание, дата, суть своими словами).
3–5. Почему — chain (2–4 звена «причина → следствие»), counter / versus / bars / grid / ring / timeline с ключевыми цифрами.
6. Поворот — то, что большинство упускает (неочевидная деталь, уровень, сравнение с прошлым), начинай с «Но…» / «А вот…».
6б. Что это значит для обычного человека — counter, versus, bars или chain с простыми последствиями.
7. Что дальше — checklist (2–3 конкретных сигнала: даты, уровни, события) или timeline.
8. cta — призыв написать кодовое слово в комментариях.
Каждая сцена отвечает на вопрос, который оставила предыдущая: «что → почему → и тогда → но → что это значит → что дальше». Без повторов одной мысли.
ЗРИТЕЛЬ — обычный человек, не трейдер. Ролик должен понять школьник и его родители:
- каждый термин объясни на лету тремя-пятью словами («Brent — главный сорт нефти в мире», «ФРС — центробанк США», «ставка — цена денег в долг»);
- каждую причину объясни через простую механику («нефти добывают больше, чем покупают, — и она дешевеет»);
- обязательно одна сцена «что это значит для обычного человека»: бензин, цены в магазинах, доллар, сбережения, ипотека — только то, что прямо следует из фактов;
- без воды: каждая фраза либо новый факт, либо объяснение. Никаких «интересно, что», «стоит отметить», «на этом фоне», «ситуация остаётся напряжённой».
- сцены разные по картинке: не больше двух headline, минимум 5 разных типов сцен.
Подряд не ставь два одинаковых типа сцен. candles — 1–2 раза, chain — 1 раз.
БЕЗ ЖАРГОНА: не используй термины профи — P/E, мультипликатор, поддержка, сопротивление, базисные пункты, доходность, ликвидность, шорт. Если без слова никак — объясни его простыми словами в той же фразе.
ЧИСЛА СОГЛАСОВАНЫ: цены и уровни одного актива одного порядка (уровень 35 долларов при цене 360 — ошибка). Каждое число — из исследования.
ДАННЫЕ СЦЕНЫ ОБЯЗАТЕЛЬНЫ: у counter есть value, у ring — pct, у versus — a_value и b_value с подписями, у bars — values и items, у chain/timeline — 2–4 items, у checklist — list.
Если для сцены нет точных цифр из исследования — не ставь этот тип, возьми hook (крупный заголовок с картинкой) или headline. Пустая сцена — брак.

СЦЕНЫ И ИХ ДАННЫЕ (поля сцены — общие для всех языков, тексты — в ru/en/uz):
- hook: value (главное число, необязательно), from (было, если число «было → стало»), decimals, dir (up/down/none), symbol (тикер для фоновой линии);
  тексты: kicker, title, accent, label (подпись под числом), prefix/suffix числа («$», «%», « млрд $»).
- candles: symbol (тикер Yahoo Finance), range (5d/1mo/3mo/6mo/1y), interval (1h для 5d, 1d для 1mo–6mo, 1wk для 1y), mark_date (ГГГГ-ММ-ДД события),
  levels (до 3 цен), level_tones (up — поддержка, down — сопротивление, gold — важный уровень, blue — средняя/ориентир);
  тексты: kicker, mark_label (2–3 слова: «отчёт», «отставка CEO»), level_labels, source. Свечи и процент изменения подставятся сами из реальных данных.
- headline: source_name (издание), tone; тексты: date («9 ноя»), text (суть новости своими словами, до 14 слов, не копируй заголовок), highlight (2–4 слова из text для маркера).
- chain: тексты items — 2–4 звена {label (до 22 символов), sub (цифра/уточнение до 34 символов)}.
- counter: value, from (необязательно — «было → стало» с перечёркиванием), decimals, tone, ref_value (необязательно — текущая цена, если value — уровень: покажем шкалу «сейчас → уровень»);
  тексты: kicker, title, accent, label, prefix, suffix, source.
- versus: a_value, b_value, a_tone, b_tone; тексты: kicker, title, accent, a_label, a_display, b_label, b_display, badge («×3», «−40%»).
- grid: total (4–20), count (сколько из них выделить), tone; тексты: kicker, title, accent, label. Для «7 из 10», «5 недель подряд».
- ring: pct (0–100), tone; тексты: kicker, title, accent, label.
- bars: values (2–5 чисел, можно отрицательные — изменение в %); тексты: kicker, title, items [{label, display}].
- timeline: тексты: kicker, title, items 3–5 [{date, label (до 30 символов)}].
- ticker: symbols (2–3 тикера Yahoo), range; тексты: kicker, title, names (короткие названия). Цены и изменения подставятся сами.
- checklist: тексты: kicker, title, list (2–3 пункта до 32 символов).
- cta: тексты: title — одно кодовое слово латиницей заглавными, одинаковое во всех языках (тикер или тема: BTC, NVDA, OIL, FED);
  kicker «Напиши в комментариях»; cta «пришлю разбор и уровни»; say «Напиши в комментариях NVDA — пришлю разбор.» (на нужном языке).

ТЕКСТЫ (ru, en, uz — узбекский латиницей, современный):
- say — что говорит диктор: 1–2 коротких предложения, 8–20 слов. Весь текст: русский 140–180 слов, английский 135–170, узбекский 120–155.
  Живо, разговорно, как рассказчик популярного канала о рынках: интрига в начале, фразы короткие, без длинных перечислений через запятые.
  ЧИСЛА В РЕЧИ — КРУГЛЫЕ И ПРОСТЫЕ: «почти 104 пункта», «около 3900 долларов», «на 19%». Дробей вроде «103,69» в речи нет — точное число покажи на экране.
  Названия бирж и сайтов в речи не произноси (издание — только «по данным Reuters», если это важно).
  Числа цифрами, проценты можно «12%». НЕ используй значок $ и сокращения (млн, млрд, тыс.) — пиши «75 тысяч долларов», «1,3 миллиарда долларов».
- beats — 1–3 слова ИЗ say этой сцены (точно как в тексте, по одному слову), на которых меняется картинка: chain — по слову на каждое звено,
  checklist и timeline — на каждый пункт, candles — 2 (событие, уровни), counter/versus/grid/ring — 1–2 (на главной цифре).
- keys — 1–2 слова из say для золотой подсветки в субтитрах.
- kicker — до 30 символов; title — до 16 символов в строке, до 2 строк через \\n; accent — 1–2 слова из title для выделения золотом.
- source — откуда цифры сцены, коротко («Reuters, 9 ноя», «данные Yahoo Finance»).
- Все надписи — на языке ролика. Переводы не дословные, естественно для носителя, те же цифры.

ФАКТЫ И ТОН:
- Только цифры и факты из исследования ниже, ничего не выдумывай. Даты и цены — точно как в фактах.
- О компаниях и людях — только то, что сообщили издания, со ссылкой («по данным Reuters», «сообщает Bloomberg»). Никого не называй виновным, без оценок и слухов.
- Политика — нейтрально, только влияние на рынок.
- Не финансовый совет: без «покупайте/продавайте», говори «сценарий», «уровень», «за чем следить».
- Без поучений и шаблонов: никаких «друзья», «давайте разберём», «важно понимать», «запомните», «подписывайтесь».
topic — заголовок ролика по-русски; category и asset (главный тикер) — из исследования.
post — подпись для соцсетей на каждом языке (2–3 предложения, без хэштегов, без ссылок и упоминания бота) и hashtags (5–8 штук).'''



JARGON = ['поддержк', 'сопротивлен', 'доходност', 'мультипликатор', 'p/e', 'базисн', 'ликвидност', 'шорт', 'волатильност', 'ликвидац', 'дивергенц', 'перекупл', 'перепрод']
CTA_SAY = {'ru': 'Напиши «{w}» в комментариях — пришлю разбор.', 'en': 'Comment “{w}” and I will send you the breakdown.', 'uz': 'Izohga «{w}» deb yozing — tahlilni yuboraman.'}
# одно кодовое слово во всех роликах — без путаницы (на экране то же слово, что говорит диктор)
CTA_WORD = {'ru': 'агент', 'en': 'agent', 'uz': 'agent'}
WORD_OF = {'GC=F': 'GOLD', 'XAUUSD=X': 'GOLD', 'SI=F': 'SILVER', 'CL=F': 'OIL', 'BZ=F': 'OIL', 'DX-Y.NYB': 'USD', '^GSPC': 'SPX', '^IXIC': 'NASDAQ', '^DJI': 'DOW'}


def cta_word(script, raw=''):
    w = re.sub(r'[^A-Z0-9]', '', str(raw or '').upper())
    if 2 <= len(w) <= 8 and w != 'TRAI': return w
    a = (script.get('asset') or '').upper().strip()
    return WORD_OF.get(a) or re.sub(r'[^A-Z0-9]', '', a.replace('-USD', ''))[:8] or 'GOLD'


def fix_cta(sc):
    # кодовое слово одно на экране и в речи на всех языках: речь для призыва пишет код, а не модель
    ctas = [x for x in sc.get('scenes') or [] if x.get('type') == 'cta']
    if not ctas: sc.setdefault('scenes', []).append({'type': 'cta'}); ctas = sc['scenes'][-1:]
    for x in ctas[:-1]: sc['scenes'].remove(x)
    c = ctas[-1]
    for L in LANGS_ALL:
        w = CTA_WORD[L]; t = c.setdefault(L, {}); t.update(title=w.upper(), say=CTA_SAY[L].format(w=w), beats=[w], keys=[w])
    if sc['scenes'][-1] is not c: sc['scenes'].remove(c); sc['scenes'].append(c)
    return sc


def has_data(x):
    # хватает ли сцене данных, чтобы картинка не была пустой
    ty, t = x.get('type'), x.get('ru') or {}
    n = lambda v: isinstance(v, (int, float))
    if ty == 'counter': return n(x.get('value'))
    if ty == 'versus': return n(x.get('a_value')) and n(x.get('b_value')) and bool(t.get('a_label') and t.get('b_label'))
    if ty == 'grid': return n(x.get('total')) and n(x.get('count')) and 0 < x['count'] <= x['total']
    if ty == 'ring': return n(x.get('pct')) and 0 < x['pct'] <= 100
    if ty == 'bars': return len(x.get('values') or []) >= 2 and len(t.get('items') or []) >= 2
    if ty in ('chain', 'timeline'): return len([i for i in (t.get('items') or []) if (i or {}).get('label')]) >= 2
    if ty == 'checklist': return len([i for i in (t.get('list') or []) if i]) >= 2 or len(t.get('items') or []) >= 2
    if ty == 'headline': return bool(t.get('text'))
    if ty in ('candles', 'ticker'): return bool(x.get('symbol') or x.get('symbols'))
    return True


def merge_edit(orig, ed):
    # редактор правит тексты, но иногда теряет данные сцен (числа, звенья цепочки) — недостающее берём из исходного сценария
    O = orig.get('scenes') or []; out = []
    for i, e in enumerate(ed.get('scenes') or []):
        o = next((y for y in O[max(0, i - 1):i + 2] if y.get('type') == e.get('type')), None)
        if o:
            for k, v in o.items():
                if k in LANGS_ALL:
                    te = e.setdefault(k, {}) if isinstance(e.get(k), dict) or k not in e else e[k]
                    for kk, vv in (v or {}).items():
                        if te.get(kk) in (None, '', []): te[kk] = vv
                elif e.get(k) in (None, '', []): e[k] = v
        out.append(e)
    ed['scenes'] = out
    return ed


STOP_WORDS = ['шпион', 'любовн', 'интим', 'арестова', 'обвиня', 'обвинен', 'подозрева', 'мошенни', 'взятк', 'коррупц', 'преступ', 'насили', 'наркот',
              'spy', 'espionage', 'affair', 'mistress', 'arrested', 'accused', 'alleged', 'fraud', 'bribe', 'criminal',
              'josus', 'ayg\'ov', 'hibsga', 'firibgar']


def make_script_story(facts, short=False):
    msg = (RULES_SHORT if short else RULES2) + '\n\nИССЛЕДОВАНИЕ:\n' + facts
    MIN, WMAX = (4, 55) if short else (5, 195)
    gc = {'temperature': 0.8, 'maxOutputTokens': 20000, 'responseMimeType': 'application/json'}
    def parse(t):
        j = json.loads(t.strip().removeprefix('```json').removeprefix('```').removesuffix('```'))
        if isinstance(j, list) and j and isinstance(j[0], dict) and 'scenes' in j[0]: j = j[0]
        if isinstance(j, dict) and 'scenes' not in j:  # иногда модель заворачивает ответ: {"script": {...}}
            j = next((v for v in j.values() if isinstance(v, dict) and 'scenes' in v), j)
        return j if isinstance(j, dict) else {}
    # Gemini иногда отдаёт урезанный сценарий (2–4 сцены) — пробуем ещё: снова со схемой, затем без схемы и с другой моделью
    sc, model, alt = None, '', [m for m in MODELS if m != MODELS[0]] + MODELS[:1]
    for att in range(4):
        hint = '' if att == 0 else ('\n\nВАЖНО: в массиве scenes ровно 4 сцены — hook, факт, что это значит, cta.' if short else '\n\nВАЖНО: в массиве scenes должно быть 7–9 сцен по структуре выше — от hook до cta.')
        try:
            if att in (0, 1):
                txt, c, model = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg + hint}]}], 'generationConfig': {**gc, 'responseSchema': SCHEMA2}}, timeout=240)
            else:
                txt, c, model = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg + hint + '\n\nОтветь JSON строго по этой схеме:\n' + json.dumps(SCHEMA2, ensure_ascii=False)}]}],
                                        'generationConfig': gc}, timeout=240, models=alt if att == 3 else None)
            got = parse(txt)
        except Exception as e:
            log(f'сценарий, попытка {att + 1}: {e}'); time.sleep(15); continue
        n = len(got.get('scenes') or [])
        if n >= MIN: sc = got; break
        log(f'сценарий короткий (попытка {att + 1}, {model}, сцен: {n}, {c.get("finishReason")}): {txt[:300]!r}')
        time.sleep(15)
    if not sc: raise RuntimeError('слишком короткий сценарий')
    for _ in range(2):  # длина: 60–80 секунд речи (13.12: по времени не ограничиваемся, главное — интерес)
        wl = [len((x.get('ru') or {}).get('say', '').split()) for x in sc['scenes']]
        if sum(wl) <= WMAX and max(wl) <= (16 if short else 24): break
        log(f'сценарий длинный ({sum(wl)} слов, самая длинная фраза {max(wl)}) — сокращаю')
        msg2 = (('Сократи этот сценарий: ровно 4 сцены, каждая фраза say — 7–14 слов, весь русский текст 35–48 слов (английский и узбекский — так же коротко). ' if short else
                 'Сократи этот сценарий: каждая фраза say — 8–20 слов, весь русский текст 140–180 слов (английский и узбекский — так же). ') +
                'Сохрани историю, цифры, интригу, типы сцен и все остальные поля; beats и keys должны остаться словами из нового say. Верни тот же JSON.\n\n' + json.dumps(sc, ensure_ascii=False))
        try:
            t2, _, _ = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg2}]}], 'generationConfig': {**gc, 'responseSchema': SCHEMA2}}, timeout=240)
            sc2 = parse(t2)
            if len(sc2.get('scenes') or []) >= MIN: sc = sc2
        except Exception as e: log('сократить не вышло:', e); break
    # Стоп-слова: обвинения, слухи и личная жизнь людей (шпионаж, связи, аресты) — даже «предполагаемые». Такие сцены переписываем,
    # а если не вышло — тему бросаем (запасная тема возьмёт другую): аккаунту не нужны претензии за клевету.
    # редактор: сверяет факты с исследованием, убирает воду и слухи, проверяет цепочку, понятность и разнообразие сцен
    try:
        t2, _, m2 = gemini({'contents': [{'role': 'user', 'parts': [{'text': (EDITOR_SHORT if short else EDITOR2) + '\n\nСЦЕНАРИЙ:\n' + json.dumps(sc, ensure_ascii=False) + '\n\nИССЛЕДОВАНИЕ:\n' + facts}]}],
                            'generationConfig': {**gc, 'temperature': 0.3, 'responseSchema': SCHEMA2}}, timeout=240)
        ed = merge_edit(sc, parse(t2))
        ok0, ok1 = sum(map(has_data, sc['scenes'])), sum(map(has_data, ed.get('scenes') or []))
        n0, n1 = len(sc['scenes']), len(ed.get('scenes') or [])
        if n1 >= MIN + (0 if short else 1) and ok1 / n1 >= ok0 / max(1, n0) - 1e-9: sc = ed; model += f' → редактор {m2}'
        else: log(f'редактор потерял данные сцен ({ok1} из {len(ed.get("scenes") or [])} против {ok0}) — оставляю сценарий писателя')
    except Exception as e: log('редактор:', e)
    for _ in range(2):  # жаргон профи — переписываем простыми словами
        jh = sorted({w for x in sc['scenes'] for w in JARGON if w in ((x.get('ru') or {}).get('say', '') + ' ' + json.dumps(x.get('ru') or {}, ensure_ascii=False)).lower()})
        if not jh: break
        log('в сценарии жаргон:', jh, '— переписываю простыми словами')
        msgj = ('Перепиши сценарий для обычного зрителя: убери профессиональные слова (' + ', '.join(jh) + ') на ВСЕХ языках — в say и в надписях. '
                'Замени их простыми словами («уровень 60 тысяч долларов» вместо «поддержка», «проценты по облигациям США» вместо «доходность»). '
                'Цифры, типы сцен и все поля сохрани; beats и keys — слова из нового say. Верни тот же JSON.\n\n' + json.dumps(sc, ensure_ascii=False))
        try:
            tj, _, _ = gemini({'contents': [{'role': 'user', 'parts': [{'text': msgj}]}], 'generationConfig': {**gc, 'temperature': 0.3, 'responseSchema': SCHEMA2}}, timeout=240)
            sj = merge_edit(sc, parse(tj))
            if len(sj.get('scenes') or []) >= MIN + (0 if short else 1) and sum(map(has_data, sj['scenes'])) >= sum(map(has_data, sc['scenes'])) - 1: sc = sj
        except Exception as e: log('переписать жаргон не вышло:', e); break
    bad = lambda t: [w for w in STOP_WORDS if w in t.lower()]
    for _ in range(2):
        hits = sorted({w for x in sc['scenes'] for L in LANGS_ALL for w in bad(json.dumps(x.get(L) or {}, ensure_ascii=False))})
        if not hits: break
        log('в сценарии слухи/обвинения:', hits, '— переписываю')
        msg3 = ('Перепиши сценарий: убери всё про личную жизнь, связи, шпионаж, аресты, обвинения и подозрения в адрес людей и компаний — даже со словом «предполагаемый». '
                'Оставь только рыночные факты: цены, проценты, даты, официальные решения и заявления компаний со ссылкой на издание. Цифры — только из исследования. '
                'Сохрани структуру, типы сцен и все поля; beats и keys — слова из нового say. Верни тот же JSON.\n\n' + json.dumps(sc, ensure_ascii=False))
        try:
            t3, _, _ = gemini({'contents': [{'role': 'user', 'parts': [{'text': msg3}]}], 'generationConfig': {**gc, 'responseSchema': SCHEMA2}}, timeout=240)
            sc3 = parse(t3)
            if len(sc3.get('scenes') or []) >= 5: sc = sc3
        except Exception as e: log('переписать не вышло:', e)
    else:
        hits = sorted({w for x in sc['scenes'] for L in LANGS_ALL for w in bad(json.dumps(x.get(L) or {}, ensure_ascii=False))})
        if hits: raise RuntimeError('в сценарии остались слухи/обвинения: ' + ', '.join(hits))
    fix_cta(sc)
    empty = [f"{i + 1}:{x.get('type')}" for i, x in enumerate(sc['scenes']) if not has_data(x)]
    if empty: log('сцены без данных станут заголовком с иллюстрацией:', ', '.join(empty))
    sc['v'] = 2
    return sc, model


# ================= v3: «логическая цепочка» (scene3.html) =================
# Тема — из проверенных новостей (Finnhub, Marketaux) + поиск Google; сценарий пишет «писатель», затем «редактор» сверяет каждый факт
# с исследованием, убирает слухи и лишнее и проверяет, что каждая сцена продолжает предыдущую. Картинка — одна «вещь» на мысль.
def http_json(url, timeout=25, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout) as r: return json.load(r)


def api_news(days=6):
    # свежие заметки с источником и датой — основа для выбора темы (без ключей — пусто, работает как раньше)
    out, now = [], datetime.datetime.now(datetime.timezone.utc)
    since = now - datetime.timedelta(days=days)
    fk, mk = os.environ.get('FINNHUB_KEY'), os.environ.get('MARKETAUX_KEY')
    if fk:
        for cat in ('general', 'crypto', 'merger'):
            try:
                for x in http_json(f'https://finnhub.io/api/v1/news?category={cat}&token={fk}')[:40]:
                    ts = x.get('datetime') or 0
                    if ts < since.timestamp() or not x.get('headline'): continue
                    out.append({'title': x['headline'], 'desc': (x.get('summary') or '')[:400], 'date': datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%d'),
                                'src': x.get('source', ''), 'tickers': [t for t in (x.get('related') or '').split(',') if t][:4]})
            except Exception as e: log('Finnhub:', cat, e)
    if mk:
        for q in ('stock plunges | shares soar | stock tumbles | shares jump', 'earnings | guidance | revenue', 'bitcoin | crypto | ether', 'oil | silver | copper | gold prices',
                  'Federal Reserve | inflation | treasury yields | jobs report', 'dollar | yen | euro | yuan'):
            try:
                j = http_json('https://api.marketaux.com/v1/news/all?' + urllib.parse.urlencode({'search': q, 'language': 'en', 'published_after': since.strftime('%Y-%m-%dT%H:%M'), 'limit': 3, 'api_token': mk}))
                for x in j.get('data', []):
                    out.append({'title': x.get('title', ''), 'desc': (x.get('description') or x.get('snippet') or '')[:400], 'date': (x.get('published_at') or '')[:10], 'src': x.get('source', ''),
                                'tickers': [e.get('symbol') for e in (x.get('entities') or []) if e.get('symbol')][:4]})
            except Exception as e: log('Marketaux:', e)
    log('новости из API:', len(out))
    return out


def asset_notes(sym, days=10):
    # заметки по главному активу: редактор сверяет с ними факты
    out, fk, mk = [], os.environ.get('FINNHUB_KEY'), os.environ.get('MARKETAUX_KEY')
    if not sym: return out
    d0, d1 = (datetime.date.today() - datetime.timedelta(days=days)).isoformat(), datetime.date.today().isoformat()
    if fk and re.fullmatch(r'[A-Z][A-Z.]{0,5}', sym):
        try:
            for x in http_json(f'https://finnhub.io/api/v1/company-news?symbol={sym}&from={d0}&to={d1}&token={fk}')[:20]:
                out.append({'title': x.get('headline', ''), 'desc': (x.get('summary') or '')[:400], 'date': datetime.datetime.fromtimestamp(x.get('datetime') or 0, datetime.timezone.utc).strftime('%Y-%m-%d'), 'src': x.get('source', '')})
        except Exception as e: log('Finnhub по активу:', e)
    if mk:
        try:
            ms = sym.replace('-USD', '').replace('^', '') if '=' not in sym else ''
            if ms:
                j = http_json('https://api.marketaux.com/v1/news/all?' + urllib.parse.urlencode({'symbols': ms, 'language': 'en', 'published_after': d0, 'limit': 3, 'api_token': mk}))
                out += [{'title': x.get('title', ''), 'desc': (x.get('description') or '')[:400], 'date': (x.get('published_at') or '')[:10], 'src': x.get('source', '')} for x in j.get('data', [])]
        except Exception as e: log('Marketaux по активу:', e)
    return out


def logo_file(sym, work):
    # логотип компании или монеты (Logo.dev, публичный ключ) → файл в папке ролика; путь — относительно шаблона
    pk = os.environ.get('LOGODEV_PK'); s = (sym or '').upper().strip()
    if not pk or not s or '=' in s or s.startswith('^'): return None
    path = ('crypto/' + s.replace('-USD', '').lower()) if s.endswith('-USD') else ('ticker/' + s)
    out = os.path.join(work, 'logo_' + re.sub(r'[^A-Z0-9]', '_', s) + '.png')
    if not os.path.exists(out):
        try:
            with urllib.request.urlopen(urllib.request.Request(f'https://img.logo.dev/{path}?token={pk}&size=160&format=png&retina=true', headers=UA), timeout=15) as r:
                if 'image' not in (r.headers.get('content-type') or ''): return None
                open(out, 'wb').write(r.read())
        except Exception as e: log('логотип', s, e); return None
    return os.path.relpath(out, HERE)


ICON_ENUM = ['gold', 'usd', 'fed', 'btc', 'oil', 'eur', 'cny', 'chart', 'news', 'bank', 'warn']
TINTS = ['gold', 'blue', 'violet', 'green', 'red', 'teal']
LT3 = {'type': 'OBJECT', 'required': ['say', 'beats'], 'properties': {
    'say': TXT(), 'beats': {'type': 'ARRAY', 'items': TXT()}, 'keys': {'type': 'ARRAY', 'items': TXT()},
    'head': TXT(), 'src': TXT(), 'date': TXT(), 'who': TXT(), 'role': TXT(), 'label': TXT(), 'note': TXT(), 'prefix': TXT(), 'suffix': TXT(),
    'left': TXT(), 'right': TXT(), 'mark_label': TXT(), 'names': {'type': 'ARRAY', 'items': TXT()},
    'items': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'properties': {'title': TXT(), 'text': TXT()}}}}}
SCHEMA3 = {'type': 'OBJECT', 'required': ['topic', 'category', 'asset', 'scenes', 'post'], 'properties': {
    'topic': TXT(), 'category': {'type': 'STRING', 'enum': list(CATS)}, 'asset': TXT(),
    'post': {'type': 'OBJECT', 'properties': {l: {'type': 'OBJECT', 'properties': {'caption': TXT(), 'hashtags': TXT()}} for l in LANGS_ALL}},
    'scenes': {'type': 'ARRAY', 'items': {'type': 'OBJECT', 'required': ['type', 'tint', 'ru', 'en', 'uz'], 'properties': {
        'type': {'type': 'STRING', 'enum': ['news', 'notify', 'quote', 'stat', 'chart', 'list', 'bars', 'calendar', 'scale', 'chain', 'cta']},
        'tint': {'type': 'STRING', 'enum': TINTS}, 'icon': TXT(), 'icons': {'type': 'ARRAY', 'items': TXT()}, 'dirs': {'type': 'ARRAY', 'items': {'type': 'STRING', 'enum': ['up', 'down', 'none']}},
        'symbol': TXT(), 'symbols': {'type': 'ARRAY', 'items': TXT()}, 'range': {'type': 'STRING', 'enum': ['5d', '1mo', '3mo', '6mo', '1y']},
        'mark_date': TXT(), 'level': NUM, 'value': NUM, 'from': NUM, 'decimals': {'type': 'INTEGER'}, 'tone': {'type': 'STRING', 'enum': ['up', 'down', 'none']},
        'values': {'type': 'ARRAY', 'items': NUM}, 'event_date': TXT(), 'word': TXT(),
        'ru': LT3, 'en': LT3, 'uz': LT3}}}}}

RULES3 = '''Ты сценарист коротких вертикальных роликов (Shorts, Reels, TikTok) о рынках. Формат — «логическая цепочка», как у лучших русскоязычных каналов:
сверху — фраза диктора, под ней ОДНА понятная вещь на экране (карточка новости, уведомление, график, большое число, календарь, цепочка).
Каждая сцена — одна мысль, и она вытекает из предыдущей: «случилось → почему → и тогда → но → что это значит → что дальше». Зритель не должен ни разу подумать «а это тут при чём».
ЗРИТЕЛЬ — обычный человек, не трейдер. Ролик должен понять школьник и его родители:
- каждый термин объясни на лету тремя-пятью словами («Brent — главный сорт нефти в мире», «ФРС — центробанк США», «ставка — цена денег в долг»);
- каждую причину объясни через простую механику («нефти добывают больше, чем покупают, — и она дешевеет»);
- обязательно одна сцена «что это значит для тебя»: бензин, цены в магазинах, доллар, сбережения, ипотека — только то, что прямо следует из фактов;
- без воды: каждая фраза либо новый факт, либо объяснение. Никаких «интересно, что», «стоит отметить», «на этом фоне», «ситуация остаётся напряжённой».

СТРУКТУРА: 8–10 сцен, 38–48 секунд речи (диктор читает бодро).
1. Крючок (1-я сцена, 1–2 секунды на чтение): самый сильный факт или число. Не вопрос «знаете ли вы», а утверждение, от которого хочется досмотреть.
2–3. Что случилось: news (новость с изданием и датой) и/или chart (настоящий график с отметкой события).
4–6. Почему и к чему привело: chain (2–3 звена), stat, bars, list, quote (официальное заявление со ссылкой).
7. Поворот: «Но…» — неочевидная деталь из фактов.
8. Что это значит для обычного человека (stat, chain или bars).
9. Что дальше: calendar (ближайшая дата события) или scale.
10. cta — кодовое слово в комментариях.
Подряд не ставь два одинаковых типа. chart и stat — каждый не больше двух раз; минимум 5 разных типов в ролике. Если есть тикер с историей цен — хотя бы один chart или list.

ВЕЩИ НА ЭКРАНЕ (поля сцены общие для всех языков; тексты — в ru/en/uz). Текст на карточке НЕ дублирует речь диктора: карточка — заголовок, число, имя, дата; диктор — объяснение.
- news: тексты src (издание — ОБЯЗАТЕЛЬНО, как в фактах: Reuters, Bloomberg, CNBC…), date («17 ноя»), head (заголовок новости, до 10 слов — НЕ повторяй say, а дай короткий газетный заголовок). icon — тикер компании (NVDA) или gold/usd/fed/btc/oil/eur/cny/news.
- notify: icons — 2–3 значка (тикеры или gold/usd/fed/btc/oil/eur/cny/bank/warn); тексты items — 2–3 уведомления {title (кто, до 24 символов), text (что, до 40 символов)}.
- quote: icon; тексты who (кто сказал), role (должность), head (суть слов, до 14 слов, без кавычек-цитат, которых нет в фактах).
- stat: value, from (необязательно, «было → стало»), decimals, tone; тексты label (над числом, 1–3 слова), prefix, suffix («$», «%», « млрд $»), note (плашка под карточкой, до 30 символов).
- chart: symbol (тикер Yahoo Finance), range (5d/1mo/3mo/6mo/1y), mark_date (ГГГГ-ММ-ДД события), level (важная цена, необязательно), tone, value и decimals (последняя цена или % изменения из фактов — запасной вариант, если котировок не будет); тексты prefix/suffix для value; тексты label (название, «Nvidia»), mark_label (1–2 слова: «отчёт»). Свечи и % изменения подставятся сами из реальных данных.
- list: symbols — 2–4 тикера Yahoo (их изменение подставится само); тексты names (короткие названия).
- bars: values (2–4 числа); тексты items [{title (подпись), text (как показать число: «+12%», «3,2 млрд $»)}].
- calendar: event_date (ГГГГ-ММ-ДД ближайшего события из фактов), icon; тексты head (что за событие, до 26 символов), note (уточнение, до 34 символов).
- scale: value, from, decimals; тексты label (что это за число), left и right (подписи краёв шкалы), prefix, suffix.
- chain: icons (по значку на звено), dirs (up/down/none для каждого звена); тексты items [{title (звено, до 22 символов), text (коротко: «↑ 5%», «крепнет»)}].
- cta: word — одно кодовое слово латиницей заглавными (тикер или тема: NVDA, BTC, OIL, FED); тексты say «Напиши NVDA в комментариях — пришлю разбор.» (на нужном языке).
tint — цвет света сцены по смыслу: red — падение, green — рост, blue — макро и ставки, violet — технологии и компании, gold — золото и сырьё, teal — крипта.

ТЕКСТЫ (ru, en, uz — узбекский латиницей, современный):
- say — что говорит диктор: одно предложение, 6–16 слов. ЧИСЛА В РЕЧИ — КРУГЛЫЕ И ПРОСТЫЕ: «почти 104 пункта», «около 3900 долларов», «на 19%», «92 процента».
  Никогда не произноси дроби вроде «103,69» или «0,4 процента» — точное число покажи на карточке (stat, chart). Названия бирж, сайтов и изданий в say не произноси — издание пиши на карточке news. Весь русский текст 140–180 слов, английский 135–170, узбекский 120–155.
  Разговорно и живо. Каждая фраза связана с предыдущей словами-связками («из-за этого», «и тогда», «но», «а значит»). Ни одной лишней детали: если факт не двигает историю — выкинь.
  Числа цифрами, проценты «12%». Не пиши значок $ и сокращения (млн, млрд) в say — «75 тысяч долларов», «1,3 миллиарда долларов».
- beats — 1–3 слова ИЗ say этой сцены (точно как в тексте), на которых появляется следующий элемент (уведомление, звено, бейдж). Для одиночной вещи — 1–2 слова.
- keys — 1 слово из say для цветной подсветки (главное слово фразы).
- Надписи на карточках — на языке ролика; переводы естественные, те же цифры.

ФАКТЫ И ТОН:
- Только факты и цифры из исследования ниже. Чего нет — не пиши. Даты и цены точно как в фактах.
- О людях и компаниях — только сообщённое изданиями, со ссылкой. Никаких слухов, обвинений, личной жизни, «предполагаемых» связей, арестов и расследований против людей.
- Политика — нейтрально, только влияние на рынок. Не финансовый совет: без «покупайте/продавайте».
- Без шаблонов: «друзья», «давайте разберём», «важно понимать», «подписывайтесь».
topic — заголовок по-русски; category и asset (главный тикер) — из исследования.
post — подпись для соцсетей на каждом языке (2–3 предложения, без хэштегов, без ссылок и упоминания бота) и hashtags (5–8 штук).'''

EDITOR3 = '''Ты строгий главный редактор финансовых роликов. Ниже сценарий и исследование с фактами. Верни исправленный сценарий — тот же JSON и та же схема.
Проверь и исправь:
1. ФАКТЫ: каждое число, дата, название и утверждение в say и на карточках должно быть в исследовании или заметках. Если нет — замени фактом из исследования или убери сцену.
2. СЛУХИ: никаких обвинений, расследований против людей, личной жизни, «предполагаемых» связей, шпионажа, арестов — на любом языке. Только рынок: цены, решения, отчёты, официальные заявления.
3. ЦЕПОЧКА: каждая сцена продолжает предыдущую (что → почему → и тогда → но → что дальше). Нет прыжков и повторов. Если связи нет — добавь связку в say или переставь сцены.
4. КРЮЧОК: первая фраза — самый сильный факт, 6–12 слов, без вступлений.
5. ЛИШНЕЕ И ПОНЯТНОСТЬ: выкинь воду и детали, которые не двигают историю. Каждый термин объяснён простыми словами, есть сцена «что это значит для обычного человека». Каждая фраза say — 6–16 слов; весь русский текст 140–180 слов.
11. КАРТОЧКИ: head у news — короткий заголовок (до 10 слов), не копия say; src у news заполнен изданием; у quote есть who и head; у chart есть value на случай, если графика не будет.
6. ДАННЫЕ СЦЕН: у каждой сцены заполнены поля для её типа (у chart — symbol, у stat — value, у chain — items, у calendar — event_date и т.д.). Если данных нет в фактах — смени тип сцены.
7. beats и keys — слова, которые точно есть в say этой сцены.
9. РЕЧЬ: числа в say круглые и простые («почти 104 пункта», «около 3900 долларов»); дробей вроде «103,69» в речи нет — точное число остаётся на карточке. Названий бирж, сайтов и изданий в say нет.
10. РАЗНООБРАЗИЕ: stat и chart — каждый не больше двух раз, минимум 5 разных типов сцен.
8. Узбекский — латиницей, современный и естественный; английский — естественный.'''

EDITOR2 = (EDITOR3.split('6. ДАННЫЕ СЦЕН')[0] + '''6. ДАННЫЕ СЦЕН: у каждой сцены заполнены поля для её типа (candles — symbol, range, interval; counter — value; versus — a_value и b_value; grid — total и count; ring — pct;
bars — values и items; chain, timeline — items; checklist — list; headline — source_name и text; cta — title). Если данных нет в фактах — смени тип сцены.
7. beats и keys — слова, которые точно есть в say этой сцены.
8. Узбекский — латиницей, современный и естественный; английский — естественный.
9. РЕЧЬ: числа в say круглые и простые; дробей вроде «103,69» в речи нет — точное число остаётся на экране. Длинных перечислений через запятые нет.
10. РАЗНООБРАЗИЕ: не больше двух headline, минимум 5 разных типов сцен, подряд нет двух одинаковых типов.
11. ПОНЯТНОСТЬ: каждый термин объяснён простыми словами, есть сцена «что это значит для обычного человека». Весь русский текст 140–180 слов. Жаргона профи (P/E, мультипликатор, поддержка, сопротивление, базисные пункты, доходность) нет — замени простыми словами.
12. ЧИСЛА СОГЛАСОВАНЫ: цены и уровни одного актива одного порядка (уровень 35 при цене 360 — ошибка: исправь по исследованию или убери). Все числа сцены совпадают с числами в say.
13. ДАННЫЕ: не удаляй сцены и не стирай числа и пункты (value, pct, values, items, list) — только исправляй их.''')


# ---------- Короткий формат (15–20 с): одна мысль, один факт, призыв ----------
SHORT_STRUCT = """СТРУКТУРА КОРОТКОГО РОЛИКА (ровно 4 сцены, 12–16 секунд речи — диктор читает бодро):
1. hook — самое сильное число или факт истории одной фразой (крупно, с картинкой под тему). Утверждение, без вступлений.
2. Один факт с доказательством на экране — candles (настоящий график актива) или counter / versus с главным числом.
3. Что это значит для обычного человека — одна простая мысль (counter, chain из 2 звеньев или hook).
4. cta — призыв написать кодовое слово в комментариях.
"""
def _short(text, kind):
    if kind == 'rules': a, b = text.index('СТРУКТУРА ('), text.index('Каждая сцена отвечает'); t = text[:a] + SHORT_STRUCT + text[b:]
    else: t = text
    for x, y in (('Весь текст: русский 140–180 слов, английский 135–170, узбекский 120–155.', 'Весь текст: русский 35–48 слов, английский 33–45, узбекский 28–40.'),
                 ('1–2 коротких предложения, 8–20 слов.', 'одно предложение, 7–14 слов.'),
                 ('обязательно одна сцена «что это значит для обычного человека»', 'сцена 3 — «что это значит для обычного человека»'),
                 ('минимум 5 разных типов сцен', '4 сцены разных типов'), ('Весь русский текст 140–180 слов.', 'Весь русский текст 35–48 слов, ровно 4 сцены.'), ('140–180 слов', '35–48 слов'), ('6–16 слов', '7–14 слов'), ('6–12 слов', '6–10 слов')):
        t = t.replace(x, y)
    return t
RULES_SHORT = _short(RULES2, 'rules')
EDITOR_SHORT = _short(EDITOR2, 'editor')


def make_script3(facts):
    gc = {'temperature': 0.8, 'maxOutputTokens': 24000, 'responseMimeType': 'application/json', 'responseSchema': SCHEMA3}
    def parse(t):
        j = json.loads(t.strip().removeprefix('```json').removeprefix('```').removesuffix('```'))
        if isinstance(j, list) and j and isinstance(j[0], dict): j = j[0]
        if isinstance(j, dict) and 'scenes' not in j: j = next((v for v in j.values() if isinstance(v, dict) and 'scenes' in v), j)
        return j if isinstance(j, dict) else {}
    sc, model = None, ''
    for att in range(3):  # писатель
        try:
            txt, c, model = gemini({'contents': [{'role': 'user', 'parts': [{'text': RULES3 + ('' if not att else '\n\nВАЖНО: 7–9 сцен, от крючка до cta.') + '\n\nИССЛЕДОВАНИЕ:\n' + facts}]}], 'generationConfig': gc}, timeout=240)
            got = parse(txt)
            if len(got.get('scenes') or []) >= 5: sc = got; break
            log(f'сценарий v3 короткий (попытка {att + 1}, {model})')
        except Exception as e: log(f'сценарий v3, попытка {att + 1}: {e}')
        time.sleep(10)
    if not sc: raise RuntimeError('слишком короткий сценарий')
    bad = lambda t: [w for w in STOP_WORDS if w in t.lower()]
    for att in range(2):  # редактор: факты, слухи, цепочка, длина
        try:
            t2, _, m2 = gemini({'contents': [{'role': 'user', 'parts': [{'text': EDITOR3 + '\n\nСЦЕНАРИЙ:\n' + json.dumps(sc, ensure_ascii=False) + '\n\nИССЛЕДОВАНИЕ:\n' + facts}]}],
                                'generationConfig': {**gc, 'temperature': 0.3}}, timeout=240)
            ed = parse(t2)
            if len(ed.get('scenes') or []) >= 5: sc = ed; model += f' → редактор {m2}'
        except Exception as e: log('редактор:', e)
        hits = sorted({w for x in sc['scenes'] for L in LANGS_ALL for w in bad(json.dumps(x.get(L) or {}, ensure_ascii=False))})
        wl = sum(len((x.get('ru') or {}).get('say', '').split()) for x in sc['scenes'])
        if not hits and wl <= 110: break
        log('после редактора ещё правки:', hits, wl, 'слов')
    hits = sorted({w for x in sc['scenes'] for L in LANGS_ALL for w in bad(json.dumps(x.get(L) or {}, ensure_ascii=False))})
    if hits: raise RuntimeError('в сценарии остались слухи/обвинения: ' + ', '.join(hits))
    sc['v'] = 3
    return sc, model


MON = {'ru': ['ЯНВАРЬ', 'ФЕВРАЛЬ', 'МАРТ', 'АПРЕЛЬ', 'МАЙ', 'ИЮНЬ', 'ИЮЛЬ', 'АВГУСТ', 'СЕНТЯБРЬ', 'ОКТЯБРЬ', 'НОЯБРЬ', 'ДЕКАБРЬ'],
       'en': ['JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE', 'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER', 'DECEMBER'],
       'uz': ['YANVAR', 'FEVRAL', 'MART', 'APREL', 'MAY', 'IYUN', 'IYUL', 'AVGUST', 'SENTABR', 'OKTABR', 'NOYABR', 'DEKABR']}


def scene_data3(s, L, script, work, logos):
    t = s.get(L) or {}; ty = s.get('type') or 'stat'
    g = lambda k, dflt='': t.get(k) if t.get(k) not in (None, '') else dflt
    sym = (s.get('symbol') or script.get('asset') or '').strip()
    def ic(v):  # значок: тикер с логотипом или встроенный символ
        v = (v or '').strip()
        v = {'BZ=F': 'oil', 'CL=F': 'oil', 'GC=F': 'gold', 'SI=F': 'gold', 'DX-Y.NYB': 'usd', 'EURUSD=X': 'eur', 'CNY=X': 'cny', '^GSPC': 'chart', '^IXIC': 'chart', '^DJI': 'chart'}.get(v.upper(), v)
        if '=' in v or v.startswith('^'): return 'chart'
        if v.lower() in ICON_ENUM: return v.lower()
        if v and v.upper() not in logos:
            f = logo_file(v, work)
            if f: logos[v.upper()] = f
        return v.upper() or 'news'
    d = {'type': ty, 'tint': s.get('tint') if s.get('tint') in TINTS else 'gold', 'v': {}}
    v = d['v']
    if ty == 'news': v.update(src=g('src') or s.get('source_name', '') or ('Рынок' if L == 'ru' else 'Bozor' if L == 'uz' else 'Markets'), head=g('head'), date=g('date')); d['icon'] = ic(s.get('icon') or sym)
    elif ty == 'notify':
        icons = s.get('icons') or []
        v['items'] = [{'icon': ic(icons[i] if i < len(icons) else 'news'), 'title': it.get('title', ''), 'text': it.get('text', '')} for i, it in enumerate(t.get('items') or [])][:3]
    elif ty == 'quote': v.update(who=g('who'), role=g('role'), text=g('head'), icon=ic(s.get('icon') or 'news'))
    elif ty == 'stat':
        val = s.get('value')
        v.update(value=val or 0, decimals=s.get('decimals') or (0 if val is None or float(val).is_integer() else 1), prefix=g('prefix'), suffix=g('suffix'), label=g('label'), note=g('note'), tone=s.get('tone') or 'none')
        if s.get('from') is not None: v['from'] = s['from']
    elif ty == 'scale':
        val = s.get('value') or 0
        v.update(value=val, decimals=s.get('decimals') or (0 if float(val).is_integer() else 1), prefix=g('prefix'), suffix=g('suffix'), label=g('label'), left=g('left'), right=g('right'))
        if s.get('from') is not None: v['from'] = s['from']
    elif ty == 'chart':
        rng = s.get('range') or '1mo'; iv = '1h' if rng == '5d' else '1wk' if rng == '1y' else '1d'
        qq = quotes(sym, rng, iv) if sym else None
        if qq and len(qq['bars']) >= 5:
            bars = agg(qq['bars'], 44); chg = (bars[-1][4] / bars[0][1] - 1) * 100
            v.update(sym=sym.replace('-USD', '').replace('=F', '').replace('^', ''), name=g('label'), period=PERIOD[L][rng], candles=[[round(b[1], 4), round(b[2], 4), round(b[3], 4), round(b[4], 4)] for b in bars],
                     badge=('+' if chg >= 0 else '−') + f'{abs(chg):.1f}%'.replace('.', ',' if L != 'en' else '.'), tone='up' if chg >= 0 else 'down', icon=ic(sym), markLabel=g('mark_label'),
                     dec=2 if bars[-1][4] < 50 else 0)
            if s.get('mark_date'):
                try:
                    md = datetime.datetime.strptime(s['mark_date'][:10], '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc).timestamp()
                    if bars[0][0] <= md + 86399 and md <= bars[-1][0] + 2 * 86400: v['mark'] = max([i for i, b in enumerate(bars) if b[0] <= md + 86399] or [0])
                except Exception: pass
            lo, hi = min(b[3] for b in bars), max(b[2] for b in bars)
            if isinstance(s.get('level'), (int, float)) and lo - (hi - lo) * 0.3 <= s['level'] <= hi + (hi - lo) * 0.3: v['level'] = s['level']
        elif s.get('value') is not None: d['type'] = 'stat'; v.update(value=s['value'], decimals=s.get('decimals') or (0 if float(s['value']).is_integer() else 1), label=g('label') or g('mark_label'), prefix=g('prefix'), suffix=g('suffix'), tone=s.get('tone') or 'none')
        else: d['type'] = 'news'; v.update(src=g('label') or sym, head=g('mark_label') or script.get('topic', ''), date=''); d['icon'] = ic(sym)
    elif ty == 'list':
        rows, names = [], t.get('names') or []
        for i, sy in enumerate((s.get('symbols') or [])[:4]):
            qq = quotes(sy, s.get('range') or '5d', '1h' if (s.get('range') or '5d') == '5d' else '1d')
            if not qq: continue
            b = qq['bars']; rows.append({'sym': sy.replace('-USD', '').replace('=F', '').replace('^', ''), 'icon': ic(sy), 'name': names[i] if i < len(names) else '',
                                         'chg': round((b[-1][4] / b[0][1] - 1) * 100, 2), 'line': [round(x[4], 4) for x in b][-40:]})
        v['rows'] = rows
    elif ty == 'bars':
        vals = s.get('values') or []
        v['rows'] = [{'label': it.get('title', ''), 'txt': it.get('text', ''), 'v': vals[i] if i < len(vals) else 0, 'tone': 'down' if (vals[i] if i < len(vals) else 0) < 0 else 'up'} for i, it in enumerate(t.get('items') or [])][:4]
    elif ty == 'calendar':
        try:
            dd = datetime.datetime.strptime((s.get('event_date') or '')[:10], '%Y-%m-%d'); v.update(month=f'{MON[L][dd.month - 1]} {dd.year}', day=str(dd.day))
        except Exception: d['type'] = 'news'; v.update(src='', head=g('head'), date=g('note'))
        v.update(note=g('head'), sub=g('note'), icon=ic(s.get('icon') or 'news'))
    elif ty == 'chain':
        icons, dirs = s.get('icons') or [], s.get('dirs') or []
        v['items'] = [{'icon': ic(icons[i] if i < len(icons) else 'news'), 'text': it.get('title', ''), 'chgTxt': it.get('text', ''),
                       **({'chg': 1 if dirs[i] == 'up' else -1} if i < len(dirs) and dirs[i] in ('up', 'down') else {})} for i, it in enumerate(t.get('items') or [])][:3]
    elif ty == 'cta':
        k, c = CTA_TXT[L]; v.update(word=re.sub(r'[^A-Z0-9]', '', str(s.get('word') or g('label') or script.get('asset') or 'TRAI').upper())[:8] or 'TRAI', note=c)
    # пустая вещь — не показываем пустой экран
    if d['type'] == 'quote' and not v.get('text'): d['type'] = 'news'; v.update(src=v.get('who') or g('src'), head=t.get('say', ''), date='')
    if (d['type'] in ('notify', 'chain') and not v.get('items')) or (d['type'] in ('list', 'bars') and not v.get('rows')) or (d['type'] == 'news' and not v.get('head')):
        d['type'] = 'stat' if s.get('value') is not None else 'news'
        if d['type'] == 'stat': v.update(value=s['value'], decimals=s.get('decimals') or 0, label=g('label'), prefix=g('prefix'), suffix=g('suffix'))
        else: v.update(src=g('src') or script.get('asset', ''), head=g('head') or t.get('say', ''), date=g('date'))
    if d.get('icon'): v['icon'] = d.pop('icon')
    return d


def phrases(words):
    # фраза сверху: целое предложение (до 8 слов), разрыв — на точке, паузе или 8-м слове
    res, cur = [], []
    for i, (wd, t) in enumerate(words):
        cur.append([wd, round(t, 3)]); nxt = words[i + 1][1] if i + 1 < len(words) else None
        if nxt is None or re.search(r'[.!?…]$', wd) or len(cur) >= 8 or (nxt - t > 0.8) or (len(cur) >= 5 and re.search(r'[,:;—]$', wd)):
            res.append({'w': cur}); cur = []
    return res


# ---------- Котировки: Yahoo Finance (без ключа) → Gate (крипта) → Stooq ----------
QUOTES = {}
UA = {'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
RANGE_DAYS = {'5d': 5, '1mo': 31, '3mo': 92, '6mo': 183, '1y': 366}
NASDAQ_IDX = {'^GSPC': 'SPX', '^IXIC': 'COMP', '^DJI': 'INDU', '^NDX': 'NDX', '^RUT': 'RUT'}
STOOQ = {'GC=F': 'gc.f', 'SI=F': 'si.f', 'CL=F': 'cl.f', 'BZ=F': 'cb.f', 'HG=F': 'hg.f', 'NG=F': 'ng.f', '^GSPC': '^spx', '^IXIC': '^ndq', '^DJI': '^dji', 'DX-Y.NYB': 'dx.f'}


GATE_FUT = {'GC=F': ['XAU_USDT'], 'XAUUSD=X': ['XAU_USDT'], 'SI=F': ['XAG_USDT'], 'CL=F': ['USOIL_USDT', 'WTI_USDT', 'CL_USDT', 'OIL_USDT'], 'BZ=F': ['UKOIL_USDT', 'BRENT_USDT', 'USOIL_USDT', 'OIL_USDT'],
            '^GSPC': ['SPX500_USDT', 'SPX_USDT', 'US500_USDT'], '^IXIC': ['NAS100_USDT', 'NDX_USDT', 'US100_USDT'], 'DX-Y.NYB': ['DXY_USDT'], 'HG=F': ['COPPER_USDT', 'XCU_USDT']}
_GATE_C = None


def gate_contract(sym):
    global _GATE_C
    if _GATE_C is None:
        try:
            with urllib.request.urlopen(urllib.request.Request('https://api.gateio.ws/api/v4/futures/usdt/contracts', headers=UA), timeout=25) as r: _GATE_C = {c['name'] for c in json.load(r) if not c.get('in_delisting')}
        except Exception as e: log('Gate, список контрактов:', e); _GATE_C = set(['XAU_USDT', 'XAG_USDT'])
    return next((c for c in GATE_FUT.get(sym, []) if c in _GATE_C), None)


def quotes(sym, rng='1mo', interval='1d'):
    k = (sym, rng, interval)
    if k in QUOTES: return QUOTES[k]
    out = None
    for host in (() if sym in GATE_FUT and gate_contract(sym) else ('query1', 'query2', 'query1')):  # на 429 — пауза и ещё попытка; золото/серебро/нефть — сразу Gate
        if host == 'query1' and out is None and QUOTES.get(('_429', sym)): time.sleep(7)
        try:
            u = f'https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval={interval}&includePrePost=false'
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r: res = json.load(r)['chart']['result'][0]
            q = res['indicators']['quote'][0]
            bars = [[t, o, h, l, c] for t, o, h, l, c in zip(res['timestamp'], q['open'], q['high'], q['low'], q['close']) if None not in (o, h, l, c)]
            if len(bars) >= 3: out = {'bars': bars, 'currency': (res.get('meta') or {}).get('currency') or 'USD', 'src': 'Yahoo Finance'}; break
        except Exception as e: log('Yahoo', sym, host, e); QUOTES[('_429', sym)] = '429' in str(e)
    if not out and sym in GATE_FUT:  # золото, серебро, нефть, индексы — вечные контракты Gate (Yahoo часто отвечает 429 серверам GitHub)
        c = gate_contract(sym)
        if c:
            try:
                gi = {'15m': '15m', '1h': '1h', '1d': '1d', '1wk': '7d'}[interval]; lim = min(900, int(RANGE_DAYS[rng] * {'15m': 96, '1h': 24, '1d': 1, '7d': 1 / 7}[gi]) + 1)
                with urllib.request.urlopen(urllib.request.Request(f'https://api.gateio.ws/api/v4/futures/usdt/candlesticks?contract={c}&interval={gi}&limit={lim}', headers=UA), timeout=20) as r: rows = json.load(r)
                bars = [[int(x['t']), float(x['o']), float(x['h']), float(x['l']), float(x['c'])] for x in rows]
                if len(bars) >= 3: out = {'bars': bars, 'currency': 'USD', 'src': 'Gate'}; log('котировки', sym, '— Gate', c)
            except Exception as e: log('Gate', sym, c, e)
    if not out and re.fullmatch(r'[A-Z0-9]+-USD', sym):  # крипта — Gate
        try:
            gi = {'15m': '15m', '1h': '1h', '1d': '1d', '1wk': '7d'}[interval]; lim = min(900, int(RANGE_DAYS[rng] * {'15m': 96, '1h': 24, '1d': 1, '7d': 1 / 7}[gi]) + 1)
            u = f'https://api.gateio.ws/api/v4/spot/candlesticks?currency_pair={sym[:-4]}_USDT&interval={gi}&limit={lim}'
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r: rows = json.load(r)
            out = {'bars': [[int(x[0]), float(x[5]), float(x[3]), float(x[4]), float(x[2])] for x in rows], 'currency': 'USD', 'src': 'Gate'}
        except Exception as e: log('Gate', sym, e)
    if not out and interval in ('1d', '1wk') and (re.fullmatch(r'[A-Z][A-Z.]{0,5}', sym) or sym in NASDAQ_IDX):  # акции, фонды и индексы США — Nasdaq (Yahoo часто отвечает 429 серверам GitHub)
        ns, classes = (NASDAQ_IDX[sym], ['index']) if sym in NASDAQ_IDX else (sym.replace('.', '-'), ['stocks', 'etf'])
        td = datetime.date.today(); fd = td - datetime.timedelta(days=max(16, RANGE_DAYS[rng]))
        num = lambda v: float(str(v).replace('$', '').replace(',', '').strip())
        for ac in classes:
            try:
                u = f'https://api.nasdaq.com/api/quote/{ns}/historical?assetclass={ac}&fromdate={fd}&limit=400&todate={td}'
                with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, 'accept': 'application/json, text/plain, */*', 'origin': 'https://www.nasdaq.com', 'referer': 'https://www.nasdaq.com/'}), timeout=20) as r: j = json.load(r)
                rows = (((j.get('data') or {}).get('tradesTable') or {}).get('rows') or [])
                bars = [[int(datetime.datetime.strptime(x['date'], '%m/%d/%Y').replace(tzinfo=datetime.timezone.utc).timestamp()), num(x['open']), num(x['high']), num(x['low']), num(x['close'])] for x in rows if x.get('open') not in (None, '', 'N/A')][::-1]
                if len(bars) >= 3: out = {'bars': bars, 'currency': 'USD', 'src': 'Nasdaq'}; break
            except Exception as e: log('Nasdaq', sym, ac, e)
    if not out and interval in ('1d', '1wk'):  # дневные — Stooq
        try:
            st = STOOQ.get(sym) or (sym[:6].lower() if sym.endswith('=X') else sym.lower() + '.us')
            with urllib.request.urlopen(urllib.request.Request(f'https://stooq.com/q/d/l/?s={urllib.parse.quote(st)}&i=d', headers=UA), timeout=20) as r: lines = r.read().decode().strip().splitlines()[1:]
            rows = [l.split(',') for l in lines][-RANGE_DAYS[rng]:]
            bars = [[int(datetime.datetime.strptime(x[0], '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc).timestamp()), *map(float, x[1:5])] for x in rows if len(x) >= 5]
            if len(bars) >= 3: out = {'bars': bars, 'currency': 'USD', 'src': 'Stooq'}
        except Exception as e: log('Stooq', sym, e)
    QUOTES[k] = out
    return out


def agg(bars, n=60):
    # не больше n свечей: соседние объединяем (время — первой свечи группы)
    if len(bars) <= n: return bars
    g = -(-len(bars) // n); out = []
    for i in range(len(bars) % g, len(bars), g):  # с конца: последняя свеча — самая свежая
        ch = bars[i:i + g]; out.append([ch[0][0], ch[0][1], max(b[2] for b in ch), min(b[3] for b in ch), ch[-1][4]])
    return out


# График как в терминале (13.12, владелец: «график какой-то не реальный»): свечи внутри дня, если источник их даёт (около 100 штук),
# иначе дневные; уровни — из сценария, а если их нет — ближайшие к цене поддержка и сопротивление по разворотам цены.
CHART_IV = {'5d': ['1h', '15m'], '1mo': ['1h', '1d'], '3mo': ['1d'], '6mo': ['1d'], '1y': ['1d', '1wk']}
LEVEL_TXT = {'ru': ('сопротивление', 'поддержка'), 'en': ('resistance', 'support'), 'uz': ('qarshilik', 'tayanch')}


BUCKETS = [900, 1800, 3600, 7200, 14400, 21600, 43200, 86400, 172800, 604800]
def candle_label(L, b):
    h = b // 3600
    if L == 'ru': return 'дневные свечи' if b == 86400 else 'недельные свечи' if b == 604800 else 'свечи 2 дня' if b == 172800 else f'свечи {b // 60} мин' if b < 3600 else f'свечи {h} ч'
    if L == 'uz': return 'kunlik shamlar' if b == 86400 else 'haftalik shamlar' if b == 604800 else '2 kunlik shamlar' if b == 172800 else f'{b // 60} daqiqalik shamlar' if b < 3600 else f'{h} soatlik shamlar'
    return 'daily candles' if b == 86400 else 'weekly candles' if b == 604800 else '2-day candles' if b == 172800 else f'{b // 60}m candles' if b < 3600 else f'{h}h candles'


def agg_time(bars, base, n=130):
    # свечи стандартного размера (1 ч, 4 ч, 6 ч, день…) по времени, чтобы их было не больше n — как на графике в терминале
    for b_ in [b for b in BUCKETS if b >= base]:
        if len(bars) * base / b_ <= n or b_ == BUCKETS[-1]: break
    if b_ <= base: return bars, base
    out = []
    for b in bars:
        k = b[0] // b_ * b_
        if out and out[-1][0] == k: o = out[-1]; o[2] = max(o[2], b[2]); o[3] = min(o[3], b[3]); o[4] = b[4]
        else: out.append([k, b[1], b[2], b[3], b[4]])
    return out, b_


def chart_quotes(sym, rng):
    best = None
    for iv in CHART_IV.get(rng, ['1d']):
        q = quotes(sym, rng, iv)
        if q and len(q['bars']) >= 60: return q, iv
        if q and (not best or len(q['bars']) > len(best[0]['bars'])): best = (q, iv)
    return best or (None, None)


def auto_levels(bars, L, w=4):
    if len(bars) < 20: return []
    last = bars[-1][4]; span = max(b[2] for b in bars) - min(b[3] for b in bars); his, los = [], []
    for i in range(w, len(bars) - w):
        win = bars[i - w:i + w + 1]
        if bars[i][2] >= max(b[2] for b in win): his.append(bars[i][2])
        if bars[i][3] <= min(b[3] for b in win): los.append(bars[i][3])
    up = sorted(p for p in his if p > last + span * 0.03); dn = sorted((p for p in los if p < last - span * 0.03), reverse=True); lab = LEVEL_TXT.get(L, LEVEL_TXT['en']); out = []
    if up: out.append({'price': round(up[0], 4), 'tone': 'down', 'label': lab[0]})
    if dn: out.append({'price': round(dn[0], 4), 'tone': 'up', 'label': lab[1]})
    return out


PERIOD = {'ru': {'5d': 'за 5 дней', '1mo': 'за месяц', '3mo': 'за 3 месяца', '6mo': 'за полгода', '1y': 'за год'},
          'en': {'5d': 'in 5 days', '1mo': 'in a month', '3mo': 'in 3 months', '6mo': 'in 6 months', '1y': 'in a year'},
          'uz': {'5d': '5 kunda', '1mo': 'bir oyda', '3mo': '3 oyda', '6mo': 'yarim yilda', '1y': 'bir yilda'}}
CTA_TXT = {'ru': ('Напиши в комментариях', 'пришлю разбор и уровни'), 'en': ('Comment the word', 'and I’ll send the breakdown'), 'uz': ('Izohga yozing', 'tahlil va darajalarni yuboraman')}


def money_prefix(sym, cur):
    return '' if (sym.endswith('=X') or sym.startswith('^') or sym == 'DX-Y.NYB') else ('$' if (cur or 'USD') == 'USD' else '')


def beat_times(ws, beats):
    out, j = [], 0
    for b in beats or []:
        nb = norm(b)
        if not nb: continue
        for i in range(j, len(ws)):
            nw = norm(ws[i][0])
            if nw and (nw.startswith(nb) or (len(nw) > 3 and nb.startswith(nw))): out.append(round(ws[i][1], 3)); j = i + 1; break
    return out


def art_of(script):
    a, cat, top = (script.get('asset') or '').upper(), script.get('category') or '', (script.get('topic') or '').lower()
    if a in ('GC=F', 'XAUUSD=X', 'GLD') or 'золот' in top: return 'gold'
    if a in ('SI=F', 'SLV') or 'серебр' in top: return 'silver'
    if a.endswith('-USD') or cat == 'crypto' or 'биткоин' in top: return 'btc'
    if a in ('CL=F', 'BZ=F', 'XOM', 'CVX') or 'нефт' in top: return 'oil'
    if a in ('NVDA', 'AMD', 'AVGO', 'TSM', 'INTC', 'MSFT', 'GOOGL', 'GOOG', 'META', 'AAPL', 'QCOM', 'ARM', 'MU', 'PLTR') or re.search(r'\bии\b|искусствен|чип', top): return 'chip'
    if cat == 'macro' or 'фрс' in top or 'ставк' in top: return 'fed'
    if 'доллар' in top or a == 'DX-Y.NYB': return 'usd'
    return 'candles'


def num_dec(v):
    # сколько знаков после запятой у числа на самом деле (4.25 → 2, 4.3 → 1, 21 → 0), не больше двух
    try: f = float(v)
    except Exception: return 0
    return 0 if f.is_integer() else min(2, len(repr(abs(f)).split('.')[1].rstrip('0')))


def unit_of(say, value, prefix, suffix):
    # диктор говорит «21 процент», а на экране «21» — подставляем знак из текста фразы (владелец 13.12)
    if prefix or suffix or value is None: return prefix, suffix
    t = (say or '').lower()
    if re.search(r'\d\s*%|процент|percent|foiz', t): return prefix, '%'
    if re.search(r'\$\s*\d|доллар|dollar', t) and not re.search(r'млрд|миллиард|billion|mlrd|трлн|trillion', t): return '$', suffix
    return prefix, suffix


def scene_data2(s, L, script):
    t = s.get(L) or {}; ty = s.get('type') or 'counter'
    if not has_data(s): ty = 'hook'  # пустую сцену не показываем: крупный заголовок + иллюстрация
    g = lambda k, dflt='': t.get(k) if t.get(k) not in (None, '') else dflt
    d = {'type': ty, 'kicker': g('kicker'), 'title': g('title') or g('label') or script.get('topic', '') if ty == 'hook' else g('title'), 'accent': g('accent'), 'source': g('source'), 'art': art_of(script)}
    sym = (s.get('symbol') or script.get('asset') or '').strip()
    if ty == 'hook' and s.get('type') != 'hook': s = {**s, 'value': s.get('value') if s.get('type') == 'counter' else None}
    if ty == 'hook':
        d.update(label=g('label'), prefix=g('prefix'), suffix=g('suffix'), dir=s.get('dir') or 'none')
        if s.get('value') is not None: d['value'] = s['value']; d['decimals'] = max(s.get('decimals') or 0, num_dec(s['value'])); d['prefix'], d['suffix'] = unit_of(t.get('say'), s['value'], d.get('prefix'), d.get('suffix'))
        if s.get('from') is not None: d['from'] = s['from']
        qq = quotes(sym, '1mo', '1d') if sym else None
        if qq: d['series'] = [b[4] for b in qq['bars']][-40:]
    elif ty == 'candles':
        rng = s.get('range') if s.get('range') in RANGE_DAYS else '1mo'
        qq, iv = chart_quotes(sym, rng) if sym else (None, None)
        if qq and len(qq['bars']) >= 5:
            bars, bsz = agg_time(qq['bars'], {'15m': 900, '1h': 3600, '1d': 86400, '1wk': 604800}.get(iv, 86400))
            # подпись «… · дневные свечи» из сценария — под настоящий размер свечей
            if re.search(r'свеч|candle|sham', d.get('kicker') or '', re.I): d['kicker'] = re.split(r'\s*·\s*', d['kicker'])[0] + ' · ' + candle_label(L, bsz)
            d.update(bars=[[round(b[1], 4), round(b[2], 4), round(b[3], 4), round(b[4], 4)] for b in bars], times=[int(b[0]) for b in bars], intraday=bsz < 86400,
                     period=PERIOD[L][rng], prefix=money_prefix(sym, qq['currency']), mark_label=g('mark_label'), source=g('source') or f'{sym} · {qq["src"]}')
            if s.get('mark_date'):
                try:
                    md = datetime.datetime.strptime(s['mark_date'][:10], '%Y-%m-%d').replace(tzinfo=datetime.timezone.utc).timestamp()
                    idx = max([i for i, b in enumerate(bars) if b[0] <= md + 86399] or [0])
                    if bars[0][0] <= md + 86399 and md <= bars[-1][0] + 2 * 86400: d['mark'] = idx  # дата вне графика — без отметки
                except Exception: pass
            lb, tn = t.get('level_labels') or [], s.get('level_tones') or []
            lo, hi = min(b[3] for b in bars), max(b[2] for b in bars); span = hi - lo
            d['levels'] = [{'price': v, 'tone': tn[i] if i < len(tn) else 'gold', 'label': lb[i] if i < len(lb) else ''} for i, v in enumerate((s.get('levels') or [])[:3])
                           if isinstance(v, (int, float)) and lo - span * 0.6 <= v <= hi + span * 0.6]  # уровень далеко от графика сплющит свечи — не рисуем
            if not d['levels']: d['levels'] = auto_levels(bars, L)
        elif s.get('value') is not None:
            d.update(type='counter', value=s['value'], decimals=s.get('decimals') or 0, label=g('mark_label'), prefix=g('prefix'), suffix=g('suffix'))
        else:
            d.update(type='hook', label=g('mark_label'), dir=s.get('dir') or 'none')
    elif ty == 'counter':
        d.update(value=s.get('value') or 0, decimals=max(s.get('decimals') or 0, num_dec(s.get('value') or 0)), label=g('label'), prefix=g('prefix'), suffix=g('suffix'), tone=s.get('tone') or '')
        d['prefix'], d['suffix'] = unit_of(t.get('say'), d['value'], d['prefix'], d['suffix'])
        if s.get('from') is not None: d['from'] = s['from']
        if s.get('ref_value'):
            gap = (d['value'] / s['ref_value'] - 1) * 100
            d['ref'] = {'value': s['ref_value'], 'label': {'ru': 'сейчас', 'en': 'now', 'uz': 'hozir'}[L], 'target': g('label'), 'gap': ('+' if gap >= 0 else '−') + f'{abs(gap):.1f}%'.replace('.', ',' if L != 'en' else '.')}
            d['label'] = ''
    elif ty == 'versus':
        d.update(a={'label': g('a_label'), 'display': g('a_display'), 'value': s.get('a_value') or 1, 'tone': s.get('a_tone') or 'gold'},
                 b={'label': g('b_label'), 'display': g('b_display'), 'value': s.get('b_value') or 1, 'tone': s.get('b_tone') or 'txt'}, badge=g('badge'))
    elif ty == 'grid': d.update(total=s.get('total') or 10, count=s.get('count') or 0, tone=s.get('tone') or 'down', label=g('label'))
    elif ty == 'ring': d.update(pct=s.get('pct') or 0, tone=s.get('tone') or 'gold', label=g('label'))
    elif ty == 'bars':
        vals = s.get('values') or []
        d['items'] = [{'label': it.get('label', ''), 'display': it.get('display', ''), 'value': vals[i] if i < len(vals) else 0} for i, it in enumerate(t.get('items') or [])]
    elif ty == 'chain': d['items'] = [{'label': it.get('label', ''), 'sub': it.get('sub', '')} for it in (t.get('items') or [])][:4]
    elif ty == 'timeline': d['items'] = [{'date': it.get('date', ''), 'label': it.get('label', '')} for it in (t.get('items') or [])][:5]
    elif ty == 'checklist': d['items'] = (t.get('list') or [it.get('label', '') for it in (t.get('items') or [])])[:4]
    elif ty == 'headline': d.update(source_name=s.get('source_name') or '', date=g('date'), text=g('text') or g('title'), highlight=g('highlight'), tone=s.get('tone') or '', source='')
    elif ty == 'ticker':
        names = t.get('names') or []; rng = s.get('range') or '5d'; its = []
        for i, sy in enumerate((s.get('symbols') or [])[:3]):
            qq = quotes(sy, rng, '1h' if rng == '5d' else '1d')
            if not qq: continue
            b = qq['bars']; its.append({'symbol': sy.replace('-USD', '').replace('=F', '').replace('^', ''), 'name': names[i] if i < len(names) else '',
                                        'price': b[-1][4], 'change': (b[-1][4] / b[0][1] - 1) * 100, 'series': [x[4] for x in b][-60:]})
        d['items'] = its
        if not its: d.update(type='hook')
    elif ty == 'cta':
        k, c = CTA_TXT[L]; d.update(title=CTA_WORD[L].upper(), kicker=k, cta=c)
    # пустые сцены не показываем пустыми
    if d['type'] in ('chain', 'timeline', 'checklist', 'bars', 'ticker') and not d.get('items'): d['type'] = 'hook'
    if d['type'] == 'ring' and not d.get('pct'): d['type'] = 'hook'
    if d['type'] == 'hook' and not d.get('title'): d['title'] = (script.get('topic') or '')[:40]
    return d


def mouth_env(v, total, fps=30):
    # громкость голоса по кадрам → насколько открыт рот (0…1); открывается быстро, закрывается чуть медленнее
    n = int(total * fps) + 1; hop = SR // fps; env = np.zeros(n)
    for i in range(n):
        j = int(i / fps * SR); sg = v[max(0, j - hop // 2): j + hop // 2]
        if len(sg): env[i] = float(np.sqrt(np.mean(sg ** 2)))
    ref = np.percentile(env[env > 0], 92) if (env > 0).any() else 1.0
    env = np.clip(env / max(ref, 1e-6), 0, 1); env = np.where(env < 0.12, 0, env)
    out, x_ = [], 0.0
    for e in env: x_ += (e - x_) * (0.65 if e > x_ else 0.4); out.append(round(float(x_), 3))
    return out


def make_video(script, L, idx, stamp, mock=False):
    work = os.path.join(OUTDIR, f'{stamp}_{idx}_{L}')
    os.makedirs(work, exist_ok=True)
    sc = script['scenes']; says = [(x[L].get('say') or '').strip() for x in sc]
    engine = 'mock' if mock else 'eleven' if os.environ.get('ELEVENLABS_API_KEY') else (os.environ.get('VOICE_ENGINE') or 'gemini')
    tok_scene = []  # (слово с пунктуацией, время, номер сцены)
    voice = None
    if engine == 'gemini':
        try:
            a, toks_rel, speech = voice_gemini(says, L, work)
            voice = np.concatenate([np.zeros(int(0.3 * SR)), a])
            tok_scene = [(w, 0.3 + t_, i) for w, t_, i in toks_rel]
        except Exception as e:
            # другой голос (Azure) не берём: ролик с чужим голосом хуже, чем пропущенный язык
            if os.environ.get('VOICE_FALLBACK') == 'azure': log('голос Gemini не получился, беру Azure:', e); engine = 'azure'
            else: raise RuntimeError(f'голос Gemini не получился ({str(e)[:160]}) — этот язык пропускаю, чужим голосом не озвучиваю')
    if voice is None:
        # по сценам: ElevenLabs или Azure дают время слов сами; между сценами паузы
        parts, wsl = [], []
        for i, say in enumerate(says):
            if engine == 'mock':
                ww = words_of(say); n = max(1, len(ww)); dur = max(2.2, n * 0.4); a = np.zeros(int(dur * SR)); ws = [[w, k * dur / n] for k, w in enumerate(ww)]
            else:
                p = os.path.join(work, f'vo_{i}.wav'); raw = tts(say, L, p); a, off = trim(read_wav(p))
                ws = align(say, [[w, max(0.0, tt - off)] for w, tt in raw])
                if not ws:
                    toks = say.split(); tot = sum(len(w) for w in toks) or 1; acc = 0
                    for w in toks: ws.append([w, acc / tot * len(a) / SR]); acc += len(w)
            parts.append(a); wsl.append(ws)
        speech = sum(len(a) for a in parts) / SR
        gap = min(0.9, max(0.25, (30 - 2.0 - 0.3 - 0.5 - speech) / max(1, len(parts) - 1)))
        vv, t = [np.zeros(int(0.3 * SR))], 0.3
        for i, (a, ws) in enumerate(zip(parts, wsl)):
            tok_scene += [(w, t + tt, i) for w, tt in ws]
            vv.append(a); t += len(a) / SR
            if i < len(parts) - 1: vv.append(np.zeros(int(gap * SR))); t += gap
        voice = np.concatenate(vv)
    # 2) таймлайн: сцена начинается с её первого слова, субтитры — по словам внутри сцены
    v3 = script.get('v') == 3; scenes, subs, v2, logos = [], [], script.get('v') in (2, 3), {}
    for i, s in enumerate(sc):
        ws = [[w, t_] for w, t_, k in tok_scene if k == i]
        d = scene_data3(s, L, script, work, logos) if v3 else scene_data2(s, L, script) if v2 else scene_data(s, L, work); st = ws[0][1] if ws else (scenes[-1]['start'] + 2.5 if scenes else 0.3)
        if v2 and not v3 and d['type'] == 'hook' and i > 0:  # сцены-заголовки после первой: иллюстрация чередуется со свечами, чтобы не было одинаковых кадров подряд
            nh = sum(1 for q in scenes if q['type'] == 'hook'); d['art'] = d['art'] if nh % 2 == 0 and d['art'] != 'candles' else 'candles'
            if d['art'] == 'candles' and d.get('dir', 'none') == 'none': d['dir'] = 'down' if re.search(r'пад|рух|обвал|дешев|теря|сниж', (s.get('ru') or {}).get('say', '').lower()) else 'up'
        d['start'] = 0.0 if i == 0 else round(max(st - (0.18 if v2 else 0.12), scenes[-1]['start'] + 0.8), 3)
        if v2: d['beats'] = beat_times(ws, (s.get(L) or {}).get('beats') or [])
        if v3 and d.get('beats') and d['type'] not in ('stat', 'scale'): d['beats'][0] = min(d['beats'][0], d['start'] + 0.3)  # карточка — сразу с фразой, без пустого экрана
        scenes.append(d)
        if v3:  # фраза сверху целиком, главное слово — цветом
            keyset = {norm(k) for k in (s[L].get('keys') or []) for k in k.split()}
            for ph in phrases(ws): ph['key'] = next((j for j, (w, _) in enumerate(ph['w']) if norm(w) in keyset), -1); subs.append(ph)
        else: subs += chunks(ws, s[L].get('keys') or [])
    t = len(voice) / SR
    outro = round(max(t + (0.7 if v3 else 0.5), 12.0 if script.get('short') else 20.0 if v3 else 28.0), 3); total = round(outro + (2.3 if v2 else 2.0), 3)  # v2 — не короче 30 с
    for i, d in enumerate(scenes): d['end'] = scenes[i + 1]['start'] if i + 1 < len(scenes) else outro
    beats = [] if v2 else [c['w'][c['key']][1] for c in subs if c.get('key', -1) >= 0]
    if v2 and not v3:  # иллюстрация «свечи» в заголовке — настоящий мини-график актива, а не нарисованный (владелец 13.12)
        asset = (script.get('asset') or '').strip(); mini = None
        for d in scenes:
            if d.get('type') != 'hook' or d.get('art') != 'candles' or not asset: continue
            if mini is None:
                qq, iv = chart_quotes(asset, '5d')
                if not qq or len(qq['bars']) < 12: qq, iv = chart_quotes(asset, '1mo')
                mini = [[round(b[1], 4), round(b[2], 4), round(b[3], 4), round(b[4], 4)] for b in agg(qq['bars'], 40)] if qq and len(qq['bars']) >= 12 else []
            if mini: d['mini'] = mini
    if v3:  # без ника и полоски прогресса — так ролик лучше попадает в рекомендации
        job = {'template': 'scene3.html', 'lang': L, 'tagline': TAGLINE[L], 'disclaimer': DISCLAIMER_SHORT[L], 'logos': logos, 'scenes': scenes, 'subs': subs, 'outro': outro, 'total': total}
    else: job = {'template': 'scene2.html' if v2 else 'scene.html', 'lang': L, 'clean': v2, 'handle': '@trai_agent_bot', 'tagline': TAGLINE[L], 'disclaimer': (DISCLAIMER_SHORT if v2 else DISCLAIMER)[L], 'scenes': scenes, 'subs': subs, 'beats': beats, 'outro': outro, 'total': total}
    v = np.concatenate([voice, np.zeros(max(0, int(total * SR) - len(voice)))])[:int(total * SR)]
    if job['template'] == 'scene2.html':  # Слиток-ведущий: рот по громкости голоса, 30 значений в секунду (выключить — MASCOT=0)
        job['mascot'] = os.environ.get('MASCOT', '1') != '0'
        if job['mascot']: job['mouth'] = mouth_env(v, total)
    jp = os.path.join(work, 'job.json'); json.dump(job, open(jp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with wave.open(os.path.join(work, 'voice.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(v, -1, 1) * 32767).astype('<i2').tobytes())
    # 3) кадры, эффекты, сведение
    subprocess.run(['node', os.path.join(HERE, 'render.cjs'), jp, os.path.join(work, 'v.mp4')], check=True)
    subprocess.run([sys.executable, os.path.join(HERE, 'sfx.py'), jp, os.path.join(work, 'sfx.wav')], check=True)
    final = os.path.join(OUTDIR, f'trai_{stamp}_{idx}_{L}.mp4')
    fc = (f'[1:a]aresample={SR},highpass=f=70,acompressor=threshold=-22dB:ratio=3.5:attack=5:release=80,volume=1.6[vo];'
          f'[2:a]volume=0.55[fx];[vo][fx]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-13:TP=-1.2:LRA=8,apad,atrim=0:{total}[a]')  # голос громче эффектов
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(work, 'v.mp4'), '-i', os.path.join(work, 'voice.wav'), '-i', os.path.join(work, 'sfx.wav'),
                    '-filter_complex', fc, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', str(SR), '-movflags', '+faststart', final], check=True)
    notes = qc_video(final, outro); make_video.notes = notes
    log(f'готово {final} · {total:.1f} с · речь {speech:.1f} с · голос {engine}' + (' · ⚠️ ' + '; '.join(notes) if notes else ' · проверка: без стоп-кадров'))
    return final, total


# ---------- Проверка готового ролика (13.12): стоп-кадры и длина звука ----------
def qc_video(path, outro):
    """Список замечаний (пустой — всё хорошо): картинка стоит дольше 2 с до концовки, звук и видео разной длины."""
    notes = []
    try:
        r = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-map', '0:v', '-vf', 'freezedetect=n=0.002:d=2', '-f', 'null', '-'], capture_output=True, text=True, timeout=600)
        st = [float(x) for x in re.findall(r'freeze_start: ([\d.]+)', r.stderr)]; en = [float(x) for x in re.findall(r'freeze_end: ([\d.]+)', r.stderr)]
        for i, a_ in enumerate(st):
            b_ = en[i] if i < len(en) else outro
            if a_ < outro - 0.5: notes.append(f'стоп-кадр {a_:.1f}–{min(b_, outro):.1f} с')
        pr = lambda sel: float(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', sel, '-show_entries', 'stream=duration', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip() or 0)
        dv, da = pr('v:0'), pr('a:0')
        if dv and da and abs(dv - da) > 0.3: notes.append(f'звук {da:.1f} с, видео {dv:.1f} с')
    except Exception as e: log('проверка ролика не удалась:', e)
    return notes


# ---------- Telegram: файлом (без сжатия) ----------
def tg_send(path, caption):
    tok, chat = os.environ.get('TG_BOT_TOKEN'), os.environ.get('TG_REVIEW_CHAT')
    if not tok or not chat: return False
    if os.path.getsize(path) > 49e6: caption += '\n\nФайл больше 50 МБ — скачай его на странице запуска в GitHub (Artifacts).'
    if os.path.getsize(path) > 49e6:
        r = subprocess.run(['curl', '-sS', '-X', 'POST', f'https://api.telegram.org/bot{tok}/sendMessage', '-d', f'chat_id={chat}', '--data-urlencode', f'text={caption[:4000]}'], capture_output=True, text=True)
    else:
        r = subprocess.run(['curl', '-sS', '-X', 'POST', f'https://api.telegram.org/bot{tok}/sendDocument', '-F', f'chat_id={chat}', '-F', f'caption={caption[:1020]}',
                            '-F', f'document=@{path};type=video/mp4'], capture_output=True, text=True)
    ok = '"ok":true' in r.stdout
    if not ok: log('Telegram не принял:', r.stdout[:300], r.stderr[:300])
    return ok


def tg_text(text):
    tok, chat = os.environ.get('TG_BOT_TOKEN'), os.environ.get('TG_REVIEW_CHAT')
    if tok and chat: subprocess.run(['curl', '-sS', '-X', 'POST', f'https://api.telegram.org/bot{tok}/sendMessage', '-d', f'chat_id={chat}', '--data-urlencode', f'text={text[:4000]}'], capture_output=True)


MOCK = {'topic': 'Всё золото мира против биткоина (проверка шаблона)', 'post': {l: {'caption': 'Проверочный ролик', 'hashtags': '#золото #gold'} for l in LANGS_ALL},
        'scenes': [
            {'type': 'hook', 'art': 'ingots', 'ru': {'say': 'Всё золото, которое люди добыли за всю историю — 220 000 тонн.', 'kicker': 'Факт дня · золото', 'title': 'Всё золото\nмира', 'keys': ['золото']}},
            {'type': 'chart', 'hours': 60, 'levels': [4128, 4061, 4092], 'tones': ['blue', 'up', 'gold'], 'zone': [4110, 4128], 'dir': 'up', 'ru': {'say': 'Над 4 128 скопились стопы продавцов — цена уже трижды к ним тянулась.', 'kicker': 'данные TRAI · 1 час', 'title': 'Где стопы', 'level_labels': ['Стопы продавцов', 'Поддержка', 'VWAP'], 'zone_label': 'цель', 'source': 'данные TRAI', 'keys': ['стопы']}},
            {'type': 'photo', 'photo_query': 'gold bars vault', 'ru': {'say': 'Центробанки скупают золото быстрее, чем когда-либо.', 'kicker': 'факт', 'title': 'Хранилища\nполнеют'}},
            {'type': 'gamma3d', 'ru': {'say': 'Гамма опционов: синее держит цену, красное разгоняет.', 'kicker': 'опционы · данные TRAI', 'title': 'Гамма 3D', 'source': 'CBOE, данные TRAI'}},
            {'type': 'walls', 'ru': {'say': 'Стена коллов на 4 150 — потолок недели.', 'kicker': 'стены опционов', 'title': 'Где потолок', 'call_label': 'Стена коллов', 'put_label': 'Стена путов', 'source': 'CBOE, данные TRAI', 'keys': ['потолок']}},
            {'type': 'big', 'value': 28.9, 'decimals': 1, 'ru': {'say': 'И стоит оно почти 29 триллионов долларов.', 'kicker': 'по цене $4 072 за унцию', 'title': 'Сколько\nоно стоит', 'label': 'Всё золото мира', 'prefix': '$', 'suffix': 'трлн', 'source': 'World Gold Council, 2025', 'keys': ['29']}},
            {'type': 'percent', 'pct': 1.6, 'ru': {'say': 'За год добывают всего около 3 500 тонн — меньше 2 процентов.', 'kicker': 'добыча за год', 'title': 'Всего 1,6%', 'label': 'от всего золота', 'sub': '≈3 500 т в год', 'source': 'World Gold Council'}},
            {'type': 'compare', 'a_value': 28.9, 'b_value': 1.57, 'ru': {'say': 'А все биткоины мира стоят в 18 раз меньше золота.', 'kicker': 'биткоин против золота', 'title': 'В 18 раз\nменьше', 'a_label': 'Золото', 'a_display': '$28,9 трлн', 'b_label': 'Биткоин', 'b_display': '$1,57 трлн', 'badge': '×18', 'source': 'ноябрь 2026'}},
            {'type': 'bars', 'values': [2.1, -1.4, 0.8, 3.2], 'ru': {'say': 'Вот как золото реагировало на решения ФРС в последние разы.', 'kicker': 'реакция на ФРС', 'title': 'За 4 раза', 'items': [{'label': 'Июнь', 'display': '+2,1%'}, {'label': 'Июль', 'display': '−1,4%'}, {'label': 'Сентябрь', 'display': '+0,8%'}, {'label': 'Октябрь', 'display': '+3,2%'}]}},
            {'type': 'pattern', 'kind': 'double_bottom', 'ru': {'say': 'Двойное дно: цена дважды отбилась от уровня и пошла вверх.', 'kicker': 'фигура графика', 'title': 'Двойное дно', 'level_label': 'линия шеи'}},
            {'type': 'ask', 'ru': {'say': 'Напиши в комментариях GOLD — и я пришлю подробный разбор.', 'kicker': 'Напиши в комментариях', 'title': 'GOLD', 'options': [], 'cta': 'и я пришлю подробный разбор'}},
        ]}


MOCK2 = {'v': 2, 'topic': 'Биткоин падает пятую неделю подряд (проверка шаблона)', 'category': 'crypto', 'asset': 'BTC-USD',
         'post': {l: {'caption': 'Проверочный ролик', 'hashtags': '#bitcoin #btc'} for l in LANGS_ALL},
         'scenes': [
             {'type': 'hook', 'value': -12.4, 'decimals': 1, 'dir': 'down', 'symbol': 'BTC-USD', 'ru': {'say': 'Биткоин падает пятую неделю подряд. Минус 12% — это 216 миллиардов долларов.', 'kicker': 'BTC · Биткоин', 'title': 'Пять недель\nподряд вниз', 'accent': 'пять вниз', 'label': 'с 4 октября · −216 млрд $', 'suffix': '%', 'beats': ['Минус', '216'], 'keys': ['пятую']}},
             {'type': 'grid', 'total': 5, 'count': 5, 'tone': 'down', 'ru': {'say': 'С начала октября каждая неделя закрылась ниже прошлой. Пять из пяти.', 'kicker': 'Недельные закрытия', 'title': '5 из 5 недель\nв минусе', 'accent': '5', 'label': '−3,3% · −2,0% · −2,4% · −2,3% · −3,2%', 'beats': ['каждая', 'Пять'], 'keys': ['Пять']}},
             {'type': 'candles', 'symbol': 'BTC-USD', 'range': '1mo', 'interval': '1d', 'mark_date': '2026-11-04', 'levels': [81765, 73176], 'level_tones': ['gold', 'blue'], 'ru': {'say': 'После выборов в США цена отскочила до 81 тысячи — и за пару дней отдала весь рост.', 'kicker': 'BTC/USD · дневные свечи', 'mark_label': 'отскок после выборов', 'level_labels': ['50-дневная средняя', '200-дневная средняя'], 'source': 'Данные: Kraken', 'beats': ['отскочила', 'отдала'], 'keys': ['отдала']}},
             {'type': 'chain', 'ru': {'say': 'Почему? Из биржевых фондов за пять дней ушло больше миллиарда. Один IBIT — минус 403 миллиона за день. И цена провалилась под среднюю.', 'kicker': 'Почему падает', 'title': 'Кто продаёт', 'accent': 'продаёт', 'source': 'Потоки ETF: Farside', 'items': [{'label': 'Отток из ETF', 'sub': '−1,28 млрд $ за 5 сессий'}, {'label': 'IBIT от BlackRock', 'sub': '−403 млн $ за день, 6 ноября'}, {'label': 'Цена под 50-дневной', 'sub': '−7,3% от средней'}], 'beats': ['фондов', 'IBIT', 'провалилась'], 'keys': ['миллиарда']}},
             {'type': 'counter', 'value': 73176, 'ref_value': 75774, 'tone': 'blue', 'ru': {'say': 'Но главное — не серия. Чуть больше трёх процентов ниже лежит двухсотдневная средняя. 73 тысячи.', 'kicker': 'Главный уровень', 'title': 'До него\nвсего 3,4%', 'accent': '3,4%', 'label': '200-дневная', 'prefix': '$', 'beats': ['73'], 'keys': ['главное']}},
             {'type': 'checklist', 'ru': {'say': 'Смотрим три вещи. Неделя выше 78 тысяч прервёт серию. День под двухсотдневной сломает структуру. И потоки в фонды.', 'kicker': 'Что смотреть дальше', 'title': 'Три сигнала', 'accent': 'три', 'list': ['Недельное закрытие выше $78 239', 'Дневное закрытие у $73 176', 'Потоки ETF после выходных'], 'beats': ['Неделя', 'День', 'потоки'], 'keys': ['три']}},
             {'type': 'cta', 'ru': {'say': 'Напиши в комментариях BTC — пришлю разбор.', 'title': 'BTC', 'beats': [], 'keys': ['BTC']}},
         ]}


def one_lang(script, L, n, stamp, a, src, made, final):
    # один язык: ролик → Telegram. False — не вышел голос из-за лимита Gemini (повторим в конце, сообщение об ошибке — только после повтора)
    try:
        path, dur = make_video(script, L, n, stamp, mock=a.mock)
        p = (script.get('post') or {}).get(L) or {}
        qn = getattr(make_video, 'notes', [])
        cap = f'{script["topic"]} · {L.upper()} · {dur:.0f} с' + (f'\n⚠️ Проверь: {"; ".join(qn)}' if qn else '') + f'\n\n{p.get("caption", "")}\n{p.get("hashtags", "")}\n\nИсточники: {", ".join(src) or "—"}'
        tg_send(path, cap); made.append(path); return True
    except Exception as e:
        log(f'ошибка ({L}):', e)
        if not final and ('Gemini TTS' in str(e) or 'озвучка' in str(e)): return False
        tg_text(f'TRAI видео: не получилось собрать {L.upper()} «{script["topic"]}»: {e}'); return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--length', default=os.environ.get('VIDEO_LENGTH') or '', choices=['', 'full', 'short'])  # short — 15–20 с: одна мысль, один факт, призыв
    ap.add_argument('--count', type=int, default=1); ap.add_argument('--langs', default='ru,en,uz'); ap.add_argument('--formats', default='')
    ap.add_argument('--mode', default='story', choices=['story', 'gold'])  # story — истории любого рынка за неделю; gold — старые темы про золото
    ap.add_argument('--mock', action='store_true')
    ap.add_argument('--style', default=os.environ.get('VIDEO_STYLE') or 'v2', choices=['v2', 'v3'])  # v2 — фирменный вид (scene2.html) с новым сценарием; v3 — карточки (scene3.html)
    a = ap.parse_args(); langs = [l for l in a.langs.split(',') if l in LANGS_ALL]
    os.makedirs(OUTDIR, exist_ok=True)
    hist = json.load(open(HIST, encoding='utf-8')) if os.path.exists(HIST) else []
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M')
    order = [f for f in (a.formats.split(',') if a.formats else []) if f in FORMATS] or ['levels', 'hype', 'pattern', 'options', 'news', 'indicators', 'fact']
    start = len(hist) % len(order) if not a.formats else 0
    made = []; cats_run = []
    spare = 2 if not a.mock else 0  # запасные темы: если тема сорвалась, пробуем другую, чтобы роликов было сколько нужно
    n, done = -1, 0
    while done < a.count and n + 1 < a.count + spare:
        n += 1
        fmt = ('short' if a.length == 'short' else 'story') if a.mode == 'story' else order[(start + n) % len(order)]
        try:
            if a.mode == 'story':
                if a.mock:
                    script, src, models = json.loads(json.dumps(MOCK2)), ['проверка'], 'mock'; langs = ['ru']; p0 = 86500.0; bb = []
                    for k in range(32): o = p0; p0 *= 1 + float(np.sin(k / 3) * 0.012 - 0.004); bb.append([1791417600 + k * 86400, o, max(o, p0) * 1.006, min(o, p0) * 0.994, p0])
                    QUOTES[('BTC-USD', '1mo', '1d')] = {'bars': bb, 'currency': 'USD', 'src': 'mock'}
                else:
                    # разнообразие: категория не как у двух последних роликов и не как у уже сделанных в этом запуске
                    avoid = set(cats_run) | {h.get('category') for h in hist[-2:] if h.get('category')}
                    facts, src, m1, cat = research_story(hist, avoid); log('история/факты:', m1, facts[:500].replace('\n', ' '))
                    cats_run.append(cat)  # даже если сценарий не выйдет, запасная тема возьмёт другую категорию
                    if True:
                        am = re.search(r'АКТИВ[^\n]*?\(([A-Z^][A-Z0-9.=^-]{0,9})\)', facts) or re.search(r'АКТИВ[^\n]*?\b([A-Z]{2,5}(?:-USD|=[FX])?)\b', facts); an = asset_notes(am.group(1)) if am else []
                        if an: facts += '\n\nЗАМЕТКИ ПО АКТИВУ (Finnhub, Marketaux):\n' + fmt_items(an); src = list(dict.fromkeys(src + [x['src'] for x in an if x['src']]))[:10]
                    script, m2 = make_script3(facts) if a.style == 'v3' else make_script_story(facts, short=a.length == 'short')
                    if a.length == 'short': script['short'] = True
                    models = f'{m1}, {m2}'
                    script['category'] = script.get('category') or cat
                    json.dump({'facts': facts, 'sources': src, 'script': script}, open(os.path.join(OUTDIR, f'script_{stamp}_{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                cats_run.append(script.get('category') or '')
            elif a.mock:
                script, src, models = MOCK, ['проверка'], 'mock'; langs = ['ru']; p0 = 4080.0; bb = []
                for k in range(200): o = p0; p0 += float(np.sin(k / 9) * 4 + np.cos(k / 3.1) * 3); bb.append([k * 3600, o, max(o, p0) + 3, min(o, p0) - 3, p0])
                gz = [[round(float(np.exp(-((4000 + j * 10 - 4080 - 30) / 45) ** 2) * 90 * (1 + .3 * np.sin(i / 5)) - np.exp(-((4000 + j * 10 - 4080 + 50) / 40) ** 2) * 80), 2) for j in range(41)] for i in range(60)]
                ks = [{'price': 3900 + k * 10, 'call': round(float(np.exp(-((3900 + k * 10 - 4150) / 60) ** 2) * 180), 1), 'put': -round(float(np.exp(-((3900 + k * 10 - 4000) / 60) ** 2) * 150), 1)} for k in range(41)]
                DATA.update({'bars': bb, 'market': {}, 'gamma_hist': {'z': gz, 'prices': [4000 + j * 10 for j in range(41)], 'price': 4080}, 'gamma': {'strikes': ks, 'xau': 4080, 'call_wall': 4150, 'put_wall': 4000}})
            else:
                facts, src, m1 = research(fmt, [h['topic'] for h in hist]); log('тема/факты:', m1, facts[:400].replace('\n', ' '))
                script, m2 = make_script(facts, fmt); models = f'{m1}, {m2}'
                json.dump({'facts': facts, 'sources': src, 'script': script}, open(os.path.join(OUTDIR, f'script_{stamp}_{n}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            log('сценарий:', script['topic'])
            for k, sc_ in enumerate(script['scenes']): log(f'  {k + 1}. {sc_["type"]}: {(sc_.get("ru") or {}).get("say", "")}')
            retry = []
            for L in langs + ['_retry']:
                if L == '_retry':
                    if not retry: break
                    log('повтор языков после паузы (лимит озвучки):', ', '.join(retry)); time.sleep(int(os.environ.get('TTS_RETRY_WAIT') or 120))
                    tts_gemini_whole.dead = set()
                    for L2 in retry: one_lang(script, L2, n, stamp, a, src, made, final=True)
                    break
                if not one_lang(script, L, n, stamp, a, src, made, final=False): retry.append(L)
            hist.append({'date': stamp, 'format': fmt, 'topic': script['topic'], 'category': script.get('category', ''), 'asset': script.get('asset', '')})
            done += 1
        except Exception as e:
            log('ошибка темы:', e)
            if done < a.count and n + 1 >= a.count + spare: tg_text(f'TRAI видео: не получилось сделать ролик ({fmt}): {e}')
    if not a.mock: json.dump(hist[-200:], open(HIST, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('роликов:', len(made))
    if not made: sys.exit(1)


if __name__ == '__main__':
    main()
