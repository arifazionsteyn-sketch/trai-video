// Ролики для телефонов на витрине TRAi: настоящие разделы dev-сайта в размере iPhone (393×852, ×2), по ~11 с.
// Робот-просмотрщик, только чтение. node video/phone_clips.cjs out_dir · CLIPS=flow,chat,room,news · LANGS=ru,en,uz
// Кадры снимаются через Chrome DevTools (screencast), склеиваются ffmpeg в mp4 600×1300 + постер jpg.
// Чат: робот не может отправлять сообщения, поэтому ответ на вопрос — настоящий текст последнего анализа агентов (вывод главного аналитика),
// подставленный вместо запроса к ИИ.
const { chromium } = require('playwright'); const crypto = require('crypto'); const fs = require('fs'), path = require('path'); const { execFileSync } = require('child_process');
const SITE = (process.env.SITE || 'https://trai-gold-git-dev-steyn1.vercel.app').replace(/\/$/, '');
const OUT = path.resolve(process.argv[2] || 'clips');
const CLIPS = (process.env.CLIPS || 'flow,chat,room,news').split(',').filter(Boolean), LANGS = (process.env.LANGS || 'ru,en,uz').split(',').filter(Boolean);
const LEN = +(process.env.CLIP_SEC || 11) * 1000;
const POSTER = { chat: 8, flow: 7.5, room: 3, news: 6 };
const key = crypto.createHmac('sha256', process.env.TG_BOT_TOKEN || '').update('trai-view-v1').digest('hex');
const UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
const sleep = ms => new Promise(r => setTimeout(r, ms));
// плавная прокрутка к блоку (страница сама решает, что прокручивать: окно или раздел)
const glide = (p, sel, block = 'start', top = 84) => p.evaluate(([s, b, m]) => { const e = [...document.querySelectorAll(s)].find(x => x.offsetParent); if (!e) return false; e.style.scrollMarginTop = m + 'px'; e.scrollIntoView({ behavior: 'smooth', block: b }); return true; }, [sel, block, top]).catch(() => false);

async function record(p, name, script) {
  const dir = fs.mkdtempSync(path.join(require('os').tmpdir(), 'clip-')); const frames = [];
  const cdp = await p.context().newCDPSession(p);
  cdp.on('Page.screencastFrame', f => { frames.push({ t: f.metadata.timestamp, d: f.data }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {}); });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 786, maxHeight: 1704, everyNthFrame: 1 });
  const t0 = Date.now(); await script(); const rest = LEN - (Date.now() - t0); if (rest > 0) await sleep(rest);
  await cdp.send('Page.stopScreencast'); await cdp.detach().catch(() => {});
  if (frames.length < 10) throw new Error(`${name}: мало кадров (${frames.length})`);
  // кадры приходят, только когда экран меняется: длительность каждого — до следующего кадра
  const list = []; frames.forEach((f, i) => { const fn = path.join(dir, `f${String(i).padStart(5, '0')}.jpg`); fs.writeFileSync(fn, Buffer.from(f.d, 'base64')); const dur = i < frames.length - 1 ? Math.max(0.001, frames[i + 1].t - f.t) : Math.max(0.1, LEN / 1000 - (f.t - frames[0].t)); list.push(`file '${fn}'\nduration ${dur.toFixed(4)}`); });
  list.push(`file '${path.join(dir, `f${String(frames.length - 1).padStart(5, '0')}.jpg`)}'`);
  fs.writeFileSync(path.join(dir, 'list.txt'), 'ffconcat version 1.0\n' + list.join('\n'));
  const mp4 = path.join(OUT, name + '.mp4'), jpg = path.join(OUT, name + '.jpg');
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', path.join(dir, 'list.txt'), '-vf', 'fps=30,scale=600:-2:flags=lanczos,format=yuv420p', '-t', String(LEN / 1000), '-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-profile:v', 'high', '-movflags', '+faststart', '-an', mp4]);
  // постер — то, что видно до загрузки видео и на боковых телефонах
  // постер берётся по времени, а не по номеру кадра: в начале ролика кадров больше (всё движется)
  const at = frames[0].t + (POSTER[name.split('_')[0]] ?? 6), mid = frames.find(f => f.t >= at) || frames[frames.length - 1];
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', 'pipe:0', '-vf', 'scale=600:-2:flags=lanczos', '-q:v', '4', jpg], { input: Buffer.from(mid.d, 'base64') });
  console.log('ролик', name, frames.length, 'кадров', (fs.statSync(mp4).size / 1024).toFixed(0), 'КБ');
  fs.rmSync(dir, { recursive: true, force: true });
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const b = await chromium.launch({ executablePath: fs.existsSync('/usr/bin/google-chrome') ? '/usr/bin/google-chrome' : undefined, args: ['--no-sandbox'] });
  const errs = [];
  for (const lang of LANGS) {
    const ctx = await b.newContext({ viewport: { width: 393, height: 852 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: UA, locale: { ru: 'ru-RU', en: 'en-US', uz: 'uz-UZ' }[lang] || 'ru-RU', timezoneId: 'Asia/Tashkent' });
    await ctx.addInitScript(l => { try { localStorage.setItem('trai.lang', JSON.stringify(l)); localStorage.setItem('lang', l); localStorage.setItem('lang_src', 'user'); localStorage.setItem('trai.tourDone', '1'); localStorage.setItem('trai.ck', '1'); localStorage.setItem('trai.ck2', '"all"'); localStorage.removeItem('trai.chat'); } catch {}
      // панель Vercel на предпросмотре в ролик не попадает
      addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = 'vercel-live-feedback,#vercel-live-feedback{display:none!important}'; document.head.append(s); }); }, lang);
    let chatReply = null;
    await ctx.route('**/*', async rt => {
      const r = rt.request(), u = r.url();
      if (u.startsWith(SITE + '/api/chat') && r.method() === 'POST' && chatReply) { await sleep(2300); return rt.fulfill({ contentType: 'application/json', body: JSON.stringify(chatReply) }); }
      return u.startsWith(SITE) ? rt.continue({ headers: { ...r.headers(), 'x-trai-view': key, 'x-vercel-skip-toolbar': '1' } }) : rt.continue();
    });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(lang + ': ' + e.message));
    await p.goto(SITE + '/#overview', { waitUntil: 'domcontentloaded' }); await sleep(14000);
    if (await p.evaluate(() => { const e = document.querySelector('#lUser'); return !!(e && e.offsetParent); })) throw new Error('робот не вошёл на сайт');
    const go = async (v, ms) => { await p.evaluate(v => { location.hash = v; }, v); await sleep(ms); await p.evaluate(() => scrollTo(0, 0)); await sleep(500); };
    for (const c of CLIPS) {
      const name = `${c}_${lang}`;
      try {
        // поток ордеров: цифры сверху, потом стакан и лента сделок, которые бегут в реальном времени
        if (c === 'flow') { await go('flow', 12000); await record(p, name, async () => { await sleep(2000); await glide(p, '.fl-dom', 'start', 76); await sleep(4400); await glide(p, '.fl-tp', 'start', 150); }); }
        // новости: сводка, потом глобус событий, потом календарь
        if (c === 'news') { await go('news', 9000); await record(p, name, async () => { await sleep(1800); if (!await glide(p, '#c-globe', 'center')) console.error('news: нет глобуса'); }); }
        if (c === 'room') {
          await go('agents', 9000);
          await record(p, name, async () => { await sleep(5600); // комната, потом вход в компьютер главного аналитика
            await p.evaluate(async () => { const u = performance.getEntriesByType('resource').map(e => e.name).find(n => /\/assets\/room\.js/.test(n)); if (u) (await import(u)).focusDesk?.('chief'); }).catch(() => {}); });
          await p.keyboard.press('Escape').catch(() => {}); await p.evaluate(() => document.querySelector('.mon-close, [data-mon-close]')?.click()).catch(() => {});
        }
        if (c === 'chat') {
          await go('overview', 6000);
          const sum = await p.evaluate(() => { const t = document.querySelector('.vs-sum')?.textContent?.trim(); const h = document.querySelector('.vs-stamp h3')?.textContent?.trim(); return t ? (h ? `**${h}**\n\n${t}` : t) : null; });
          if (!sum) throw new Error('нет текста анализа для ответа в чате');
          chatReply = { reply: sum, suggest: [] };
          await p.evaluate(() => { try { localStorage.removeItem('trai.chat'); } catch {} });
          await record(p, name, async () => {
            await sleep(700); await p.click('#chatBtn').catch(() => {}); await sleep(1400);
            await p.click('.ch-card').catch(() => {}); });
          await p.evaluate(() => { document.body.classList.remove('chat-on'); try { localStorage.removeItem('trai.chat'); } catch {} }); chatReply = null;
        }
      } catch (e) { errs.push(`${name}: ${e.message}`); console.error(name, e.message); }
    }
    await ctx.close();
  }
  fs.writeFileSync(path.join(OUT, 'errors.txt'), errs.join('\n') || 'нет ошибок');
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
