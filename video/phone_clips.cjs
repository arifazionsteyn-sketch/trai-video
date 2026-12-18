// Ролики для телефонов на витрине TRAi: настоящие разделы сайта в размере iPhone (393×852, ×2), короткие (CLIP_SEC, по умолчанию 5 с).
// 19.12: «Обзор» — сработавший сигнал (продажа 13.12, тейк +55 $), разделы пролистываются до конца, в комнате — компьютеры «Объёмы» и главного, гамма приближается.
// Все разделы, кроме настроек: Обзор, Агенты, Новости, Техника, Поток ордеров, Доктор Стрэндж, Гамма 3D, Рынок, Наблюдатель,
// Журнал, Точность, Рефералы и Чат с ИИ. Самое интересное — в первые 4 секунды (на витрине экран меняется каждые ~4 с).
// Робот-просмотрщик, только чтение. node video/phone_clips.cjs out_dir · CLIPS=overview,room,... · LANGS=ru,en,uz · SITE=...
// Кадры снимаются через Chrome DevTools (screencast), склеиваются ffmpeg в mp4 600×1300 + постер jpg.
// Личные данные владельца на витрину не попадают: журнал сделок и рефералы показываются на примере (подменённые ответы API),
// чат отвечает настоящим текстом последнего анализа (робот не может отправлять сообщения).
const { chromium } = require('playwright'); const crypto = require('crypto'); const fs = require('fs'), path = require('path'), os = require('os'); const { execFileSync } = require('child_process');
const SITE = (process.env.SITE || 'https://trai-gold-git-dev-steyn1.vercel.app').replace(/\/$/, '');
const OUT = path.resolve(process.argv[2] || 'clips');
const ALL = 'overview,room,news,tech,flow,strange,gamma,market,watch,journal,accuracy,ref,chat';
const CLIPS = (process.env.CLIPS || ALL).split(',').filter(Boolean), LANGS = (process.env.LANGS || 'ru,en,uz').split(',').filter(Boolean);
const LEN = +(process.env.CLIP_SEC || 6) * 1000; // 19.12: 6 с — разделы пролистываются до конца, в комнате агентов открываются два компьютера
// с какой секунды ролика брать постер (его видно до загрузки видео)
const POSTER = { overview: 3.8, room: 2.2, news: 1.5, tech: 2.8, flow: 1, strange: 2.4, gamma: 2.0, market: 2.8, watch: 2.8, journal: 2.8, accuracy: 2.8, ref: 2.8, chat: 3.8 };
const key = crypto.createHmac('sha256', process.env.TG_BOT_TOKEN || '').update('trai-view-v1').digest('hex');
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
const sleep = ms => new Promise(r => setTimeout(r, ms));
// плавно прокрутить к блоку (отступ сверху — под шапку сайта)
const glide = (p, sel, block = 'start', top = 84, behavior = 'smooth') => p.evaluate(([s, b, m, bh]) => { const e = [...document.querySelectorAll(s)].find(x => x.offsetParent); if (!e) return false; e.style.scrollMarginTop = m + 'px'; e.scrollIntoView({ behavior: bh, block: b }); return true; }, [sel, block, top, behavior]).catch(() => false);
// плавно прокрутить страницу на dy пикселей за ms (ищет, что прокручивается: окно или раздел)
const pan = (p, dy, ms) => p.evaluate(([dy, ms]) => new Promise(res => {
  const se = document.scrollingElement; let el = document.querySelector('.mon .mon-body') || se; // открыт компьютер агента — листаем его
  if (el === se && se.scrollHeight - innerHeight < 60) el = [...document.querySelectorAll('.view, main, section, div')].find(e => { const s = getComputedStyle(e); return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 60 && e.offsetParent; }) || se;
  if (dy === 'end') dy = Math.max(0, el.scrollHeight - el.clientHeight - el.scrollTop);
  const y0 = el.scrollTop, t0 = performance.now(), ease = t => t < .5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
  const f = now => { const k = Math.min(1, (now - t0) / ms); el.scrollTop = y0 + dy * ease(k); if (k < 1) requestAnimationFrame(f); else res(); };
  requestAnimationFrame(f);
}), [dy, ms]).catch(() => {});

// ---------- пример журнала сделок и рефералов (не настоящие данные владельца) ----------
async function demoJournal() {
  const tmp = path.join(os.tmpdir(), 'jstats.mjs');
  // файл сайта закрыт входом: берём его как робот-просмотрщик
  const js = await (await fetch(SITE + '/assets/shared/jstats.js', { headers: { 'x-trai-view': key } })).text();
  if (!/export function stats/.test(js)) throw new Error('не получилось взять jstats.js с сайта');
  fs.writeFileSync(tmp, js);
  const { annotate, stats } = await import(tmp);
  const P = 3640, now = Date.now();
  // направление, сдвиг входа от цены, стоп и тейк в пунктах, итог (tp | sl | пункты), лот, по плану, эмоция
  const T = [['BUY', -42, 14, 28, 'tp', .1, 'plan', 'calm'], ['SELL', -30, 12, 24, 'tp', .1, 'plan', 'confident'], ['BUY', -18, 15, 30, 'sl', .12, 'own', 'fomo'],
    ['SELL', -25, 10, 20, 'tp', .1, 'plan', 'calm'], ['BUY', -8, 12, 24, 9, .1, 'plan', 'calm'], ['BUY', 4, 14, 28, 'sl', .15, 'against', 'revenge'],
    ['SELL', 12, 12, 30, 'tp', .1, 'plan', 'confident'], ['SELL', 6, 11, 22, 'tp', .08, 'plan', 'calm'], ['BUY', -6, 13, 26, 'sl', .1, 'own', 'greed'],
    ['SELL', 2, 12, 24, 'tp', .1, 'plan', 'calm'], ['BUY', -14, 15, 30, 'tp', .1, 'plan', 'confident'], ['SELL', 9, 12, 24, -4, .1, 'plan', 'tired']];
  const trades = T.map(([dir, off, sp, tp, res, lot, plan, emotion], i) => {
    const s = dir === 'BUY' ? 1 : -1, entry = P + off, t = { id: 'demo' + i, at: now - (12 - i) * 0.9 * 864e5 - (i % 3) * 3 * 3600e3, dir, entry, stop: entry - s * sp, tp: entry + s * tp, lot, plan, emotion };
    t.exit = res === 'tp' ? t.tp : res === 'sl' ? t.stop : entry + s * res; return t;
  });
  trades.push({ id: 'demo12', at: now - 3 * 3600e3, dir: 'SELL', entry: P + 4, stop: P + 16, tp: P - 20, lot: .1, plan: 'plan', emotion: 'calm' });
  return { trades: annotate(trades, 100).reverse(), stats: stats(trades, 100), review: null, settings: { balance: 5000, risk: 1 }, draft: null, closed: [] };
}
function demoRef() {
  const now = Date.now(), day = 864e5, names = ['Ал***р', 'Ди***а', 'Ти***р', 'Ма***а', 'Ру***н', 'Се***а', 'Жа***р', 'Ка***а', 'Ба***р', 'Ни***а'];
  const list = names.map((name, i) => ({ name, at: now - (i * 2.6 + 1) * day, st: i % 3 === 0 ? 'paid' : i % 3 === 1 ? 'tg' : 'new' }));
  const log = [0, 1, 3, 4, 6, 7, 9].map((i, k) => ({ t: now - (i * 3.1 + 1) * day, who: names[i], usd: k % 2 ? 69.9 : 34.9, rate: 15, com: k % 2 ? 10.49 : 5.24, rev: 0, hold: k < 2 ? 1 : 0 }));
  const hits = Array.from({ length: 140 }, (_, i) => now - ((i * 7919) % 30) * day - (i % 24) * 3600e3).sort((a, b) => b - a);
  return { code: 'GOLD7K2Q', link: SITE + '/?ref=GOLD7K2Q', bot_link: '', tiers: [{ from: 0, rate: 10, need_buyers: 0 }, { from: 50, rate: 15, need_buyers: 5 }, { from: 150, rate: 20, need_buyers: 15 }, { from: 500, rate: 25, need_buyers: 50 }],
    cur: 1, rate: 15, invited: 63, registered: 63, buyers: 9, months: 12, next: { from: 150, rate: 20, need_buyers: 15, left: 87, left_buyers: 6 },
    earn: 412.6, out: 150, balance: 214.1, pending: 48.5, freeze_days: 14, min_payout: 50, req: null,
    gift: { need_invited: 3, need_buyers: 1, days: 30, done: true, ready: false }, by: false, can_enter: false, list, log,
    hist: { com: log.map(x => [x.t, x.com]), hits, joins: list.map(x => x.at) }, clicks: hits.length };
}

// ---------- сработавший сигнал для ролика «Обзор» (19.12, владелец: «взял в пример тот вход, что не сработал — пусть возьмёт то, что сработало») ----------
// Настоящая продажа из истории сигналов: анализ 13.12 23:05 UTC, вход 3 747,81 (цена дошла 14.12 около 00:00), стоп 3 787,81,
// тейк 3 692,81 (взят 14.12 в 08:15, +55 $). На сайте такой план показывается закрытым по тейку — это и снимаем.
const WIN = { at: 1797203154000, price: 3725.41, entry: 3747.81, stop: 3787.81, tp: 3692.81, tp1: 3720.81,
  from0: 1797163200, to0: 1797215400, from1: 1797190800, to1: 1797247800 }; // окно графика: подход к уровню → падение к тейку
const WIN_TXT = {
  ru: { h: 'Продажа по тренду от сопротивления 3 748', s: 'Цена поднимается к сопротивлению 3 740–3 750. Продаём по нисходящему тренду от уровня: стоп за ним — 3 788, цель — 3 693.', why: 'Сопротивление 3 740–3 750 по нисходящему тренду' },
  en: { h: 'Sell with the trend from resistance at 3,748', s: 'Price is rising into resistance at 3,740–3,750. We sell with the downtrend from the level: stop above it at 3,788, target 3,693.', why: 'Resistance at 3,740–3,750 in a downtrend' },
  uz: { h: '3 748 qarshilikdan trend bo‘yicha sotish', s: 'Narx 3 740–3 750 qarshiligiga ko‘tarilmoqda. Pasayish trendi bo‘yicha darajadan sotamiz: stop uning ortida — 3 788, maqsad — 3 693.', why: 'Pasayish trendida 3 740–3 750 qarshiligi' },
};
function winLast(last, lang) {
  if (!last?.chief) return last; const T = WIN_TXT[lang] || WIN_TXT.en, a = JSON.parse(JSON.stringify(last));
  Object.assign(a, { at: WIN.at, start: WIN.at - 60e3, done: WIN.at, price: WIN.price, lang, source: 'web', routeAt: null, zsnap: null }); delete a.closed;
  Object.assign(a.chief, { decision: 'SELL', confidence: 60, headline: T.h, summary: T.s, forced_setup: null, flip_reason: null, scenarios: [], risks: [], checklist: [],
    best_setup: { direction: 'SELL', type: 'limit', entry: WIN.entry, stop: WIN.stop, tp: WIN.tp, tp1: WIN.tp1, why: T.why } });
  a.entry = { direction: 'SELL', action: 'limit', entry: WIN.entry, stop: WIN.stop, tp: WIN.tp, tp1: WIN.tp1 };
  return a;
}
// плавно сдвинуть окно графика (свечи по времени) — от одного промежутка к другому
const chartRange = (p, a, b, ms) => p.evaluate(async ([a, b, ms]) => {
  const c = window.__traiChart; if (!c) return false; const ts = c.chart.timeScale(), wait = t => new Promise(r => setTimeout(r, t));
  ts.setVisibleRange({ from: b[0], to: b[1] }); await wait(80); const L1 = ts.getVisibleLogicalRange();
  ts.setVisibleRange({ from: a[0], to: a[1] }); await wait(80); const L0 = ts.getVisibleLogicalRange();
  if (!ms || !L0 || !L1) return true;
  const t0 = performance.now(), ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  await new Promise(res => { const f = now => { const k = Math.min(1, (now - t0) / ms), e = ease(k); ts.setVisibleLogicalRange({ from: L0.from + (L1.from - L0.from) * e, to: L0.to + (L1.to - L0.to) * e }); if (k < 1) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); });
  return true;
}, [a, b, ms]).catch(() => false);

// shots = true: кадры снимками экрана подряд (для 3D-сцен, где screencast почти не присылает кадров)
async function record(p, name, script, shots = false) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'clip-')); const frames = [];
  let cdp = null, done = false, loop = null;
  if (shots) loop = (async () => { while (!done) { const t = Date.now() / 1000; const buf = await p.screenshot({ type: 'jpeg', quality: 90 }).catch(() => null); if (buf) frames.push({ t, d: buf.toString('base64') }); } })();
  else {
    cdp = await p.context().newCDPSession(p);
    cdp.on('Page.screencastFrame', f => { frames.push({ t: f.metadata.timestamp, d: f.data }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 786, maxHeight: 1704, everyNthFrame: 1 });
  }
  const t0 = Date.now(); await script(); const rest = LEN - (Date.now() - t0); if (rest > 0) await sleep(rest);
  done = true; if (loop) await loop;
  if (cdp) { await cdp.send('Page.stopScreencast'); await cdp.detach().catch(() => {}); }
  if (frames.length < (shots ? 3 : 6)) throw new Error(`${name}: мало кадров (${frames.length})`);
  // кадры приходят, только когда экран меняется: длительность каждого — до следующего кадра, последний тянется до конца ролика
  const list = []; frames.forEach((f, i) => { const fn = path.join(dir, `f${String(i).padStart(5, '0')}.jpg`); fs.writeFileSync(fn, Buffer.from(f.d, 'base64')); const dur = i < frames.length - 1 ? Math.max(0.001, frames[i + 1].t - f.t) : Math.max(0.1, LEN / 1000 - (f.t - frames[0].t)); list.push(`file '${fn}'\nduration ${dur.toFixed(4)}`); });
  list.push(`file '${path.join(dir, `f${String(frames.length - 1).padStart(5, '0')}.jpg`)}'`);
  fs.writeFileSync(path.join(dir, 'list.txt'), 'ffconcat version 1.0\n' + list.join('\n'));
  const mp4 = path.join(OUT, name + '.mp4'), jpg = path.join(OUT, name + '.jpg');
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', path.join(dir, 'list.txt'), '-vf', 'fps=30,scale=600:-2:flags=lanczos,format=yuv420p', '-t', String(LEN / 1000), '-c:v', 'libx264', '-preset', 'slow', '-crf', '25', '-profile:v', 'high', '-movflags', '+faststart', '-an', mp4]);
  // постер берётся по времени, а не по номеру кадра: в начале ролика кадров больше (всё движется)
  const at = frames[0].t + (POSTER[name.split('_')[0]] ?? 3), mid = frames.find(f => f.t >= at) || frames[frames.length - 1];
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', 'pipe:0', '-vf', 'scale=600:-2:flags=lanczos', '-q:v', '4', jpg], { input: Buffer.from(mid.d, 'base64') });
  console.log('ролик', name, frames.length, 'кадров', (fs.statSync(mp4).size / 1024).toFixed(0), 'КБ');
  fs.rmSync(dir, { recursive: true, force: true });
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const JOURNAL = await demoJournal(), REF = demoRef();
  const b = await chromium.launch({ executablePath: fs.existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined, args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const errs = [];
  for (const lang of LANGS) {
    const ctx = await b.newContext({ viewport: { width: 393, height: 852 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: UA, locale: { ru: 'ru-RU', en: 'en-US', uz: 'uz-UZ' }[lang] || 'ru-RU', timezoneId: 'Asia/Tashkent' });
    await ctx.addInitScript(l => { try { localStorage.setItem('trai.lang', JSON.stringify(l)); localStorage.setItem('lang', l); localStorage.setItem('lang_src', 'user'); localStorage.setItem('trai.tourDone', '1'); localStorage.setItem('trai.ck', '1'); localStorage.setItem('trai.ck2', '"all"'); localStorage.removeItem('trai.chat'); } catch {}
      // панель Vercel на предпросмотре в ролик не попадает
      addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'vercel-live-feedback,#vercel-live-feedback{display:none!important}'; document.head.append(s); }); }, lang);
    let chatReply = null, asUser = false, winMode = false;
    await ctx.route('**/*', async rt => {
      const r = rt.request(), u = r.url();
      if (!u.startsWith(SITE)) return rt.continue();
      const json = (o, ms = 0) => sleep(ms).then(() => rt.fulfill({ contentType: 'application/json', body: JSON.stringify(o) }));
      if (u.startsWith(SITE + '/api/chat') && r.method() === 'POST' && chatReply) return json(chatReply, 1200);
      if (winMode && u.startsWith(SITE + '/api/predictions') && r.method() === 'GET') { const res = await rt.fetch({ headers: { ...r.headers(), 'x-trai-view': key } }); const j = await res.json().catch(() => null); if (j?.last) j.last = winLast(j.last, lang); return json(j || {}); }
      if (u.startsWith(SITE + '/api/journal') && r.method() === 'GET') return json(JOURNAL);
      if (u.includes('/api/auth') && u.includes('action=ref')) return json(REF);
      // рефералы видны только обычному пользователю: на время этого ролика показываем страницу как у пользователя
      if (asUser && u.includes('/api/auth') && u.includes('action=status')) { const res = await rt.fetch({ headers: { ...r.headers(), 'x-trai-view': key } }); const st = await res.json().catch(() => ({})); return json({ ...st, role: 'user' }); }
      return rt.continue({ headers: { ...r.headers(), 'x-trai-view': key, 'x-vercel-skip-toolbar': '1' } });
    });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(lang + ': ' + e.message));
    const open = async () => { await p.goto(SITE + '/#overview', { waitUntil: 'domcontentloaded' }); await sleep(12000);
      if (await p.evaluate(() => { const e = document.querySelector('#lUser'); return !!(e && e.offsetParent); })) throw new Error('робот не вошёл на сайт'); };
    await open();
    const go = async (v, ms) => { await p.evaluate(v => { location.hash = v; }, v); await sleep(ms); await p.evaluate(() => scrollTo(0, 0)); await sleep(400); };
    // сценарий каждого раздела: подготовка (до записи) и что происходит в ролике
    const S = {
      // сработавший сигнал: свечи от подхода к уровню до тейка, затем «Вердикт» — «План закрыт по тейку · +55 $»
      overview: [async () => { winMode = true;
        // шаблон — настоящий последний анализ сайта (все разделы агентов), поверх — сделка 13.12; кладём его как анализ на этом устройстве
        const j = await (await fetch(SITE + '/api/predictions?last=1', { headers: { 'x-trai-view': key } })).json().catch(() => null);
        if (!j?.last?.chief) throw new Error('сайт не отдал последний анализ для шаблона');
        await p.evaluate(a => { try { localStorage.setItem('trai.lastAI', JSON.stringify(a)); localStorage.setItem('trai.tf2', '"60"'); localStorage.setItem('trai.mode2', '"an"'); } catch {} }, winLast(j.last, lang)); await open(); await go('overview', 4000);
        // сайт при загрузке мог подтянуть свежий анализ — ставим пример прямо в память сайта и перерисовываем
        const A = winLast(j.last, lang);
        await p.evaluate(async a => { const R = performance.getEntriesByType('resource').map(e => e.name), f = re => R.find(n => re.test(n));
          const core = await import(f(/\/assets\/core\.js/)), ch = await import(f(/\/assets\/chart\.js/));
          core.S.ai = a; try { localStorage.setItem('trai.lastAI', JSON.stringify(a)); } catch {} core.rerender(); ch.drawChart(); }, A).catch(e => console.error('пример', e.message));
        await sleep(2500);
        const hd = await p.evaluate(() => document.querySelector('.vs-stamp h3')?.textContent || ''); if (!/3[\s ,]?748/.test(hd)) throw new Error('на экране не тот анализ: ' + hd.slice(0, 60));
        const ok = await p.evaluate(() => !!document.querySelector('.vs-done.tp')); if (!ok) throw new Error('пример сигнала не закрылся по тейку');
        await chartRange(p, [WIN.from0, WIN.to0], [WIN.from1, WIN.to1], 0); await sleep(600); },
        async () => { await sleep(400); await chartRange(p, [WIN.from0, WIN.to0], [WIN.from1, WIN.to1], 2300); await sleep(350); await p.click('#sigBar').catch(() => {}); }],
      // комната агентов: компьютер «Объёмы» (профиль объёма и вывод), потом компьютер главного аналитика
      room: [() => go('agents', 8000), async () => { await sleep(500);
        const desk = id => p.evaluate(async id => { const u = performance.getEntriesByType('resource').map(e => e.name).find(n => /\/assets\/room\.js/.test(n)); if (u) (await import(u)).focusDesk?.(id); }, id).catch(() => {});
        await desk('volume'); await sleep(1250); await pan(p, 260, 700); await sleep(250);
        await p.evaluate(() => document.querySelector('.mon [data-mn="close"]')?.click()).catch(() => {}); await sleep(750);
        await desk('chief'); await sleep(1300); await pan(p, 220, 600); }],
      news: [async () => { await go('news', 8000); await glide(p, '#c-globe', 'center', 84, 'instant'); await sleep(900); }, async () => { await sleep(1400); await pan(p, 'end', 4000); }],
      tech: [() => go('tech', 7000), async () => { await sleep(400); await pan(p, 'end', 5200); }],
      flow: [async () => { await go('flow', 10000); await glide(p, '.fl-dom', 'start', 76, 'instant'); await sleep(900); }, async () => { await sleep(1200); await pan(p, 'end', 4400); }],
      strange: [() => go('strange', 9000), async () => { await sleep(900); await pan(p, 'end', 4700); }],
      // гамма: 3D-поверхность приближается колесом, потом раздел до конца
      gamma: [async () => { await go('gamma', 9000); await glide(p, '#gm3d', 'center', 84, 'instant'); await sleep(1200); }, async () => { await sleep(300);
        for (let i = 0; i < 8; i++) { await p.evaluate(() => document.querySelector('#gm3d canvas')?.dispatchEvent(new WheelEvent('wheel', { deltaY: -100, bubbles: true, cancelable: true }))).catch(() => {}); await sleep(170); }
        await sleep(500); await pan(p, 'end', 3300); }, true],
      market: [() => go('market', 7000), async () => { await sleep(400); await pan(p, 'end', 5200); }],
      watch: [() => go('watch', 7000), async () => { await sleep(600); await pan(p, 'end', 5000); }],
      journal: [() => go('journal', 6000), async () => { await sleep(400); await pan(p, 'end', 5200); }],
      accuracy: [() => go('accuracy', 7000), async () => { await sleep(400); await pan(p, 'end', 5200); }],
      ref: [async () => { asUser = true; await open(); await go('ref', 6000); }, async () => { await sleep(400); await pan(p, 'end', 5200); }],
      chat: [async () => {
        await go('overview', 4000);
        const sum = await p.evaluate(() => { const t = document.querySelector('.vs-sum')?.textContent?.trim(); const h = document.querySelector('.vs-stamp h3')?.textContent?.trim(); return t ? (h ? `**${h}**\n\n${t}` : t) : null; });
        if (!sum) throw new Error('нет текста анализа для ответа в чате');
        chatReply = { reply: sum, suggest: [] }; await p.evaluate(() => { try { localStorage.removeItem('trai.chat'); } catch {} });
      }, async () => { await sleep(200); await p.click('#chatBtn').catch(() => {}); await sleep(700); await p.click('.ch-card').catch(() => {}); }],
    };
    // рефералы снимаются последними: для них страница открывается как у пользователя
    const order = CLIPS.filter(c => c !== 'ref').concat(CLIPS.includes('ref') ? ['ref'] : []);
    for (const c of order) {
      const name = `${c}_${lang}`, sc = S[c];
      if (!sc) { errs.push(`${name}: нет сценария`); continue; }
      try { await sc[0](); await record(p, name, sc[1], !!sc[2]); }
      catch (e) { errs.push(`${name}: ${e.message}`); console.error(name, e.message); }
      // убрать за собой: монитор агента, чат
      await p.keyboard.press('Escape').catch(() => {});
      await p.evaluate(() => { document.querySelector('.mon [data-mn="close"], .mon-close, [data-mon-close]')?.click(); document.body.classList.remove('chat-on'); try { localStorage.removeItem('trai.chat'); } catch {} }).catch(() => {});
      chatReply = null;
      if (winMode) { winMode = false; await p.evaluate(() => { try { localStorage.removeItem('trai.lastAI'); } catch {} }).catch(() => {}); await open().catch(e => errs.push(`${name}: ${e.message}`)); }
    }
    asUser = false;
    await ctx.close();
  }
  fs.writeFileSync(path.join(OUT, 'errors.txt'), errs.join('\n') || 'нет ошибок');
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
