# Ролик с талисманом «Слиток»: голос ElevenLabs (время слов — из ответа ElevenLabs) → job.json для mascot/scene.html.
# python3 build.py run.json voice.wav job.json
#   run.json: words [[слово, начало, конец], …] (теги вроде [curious] пропускаются), keys — главные слова (золотом),
#             anchors — имя → слово, по которому сцена делает действие (время берётся из голоса).
#   voice.wav: если есть — рот талисмана открывается по громкости голоса; если нет — по словам (для проверки без звука).
import json, os, re, sys, wave
import numpy as np

FPS, OFF = 30, 0.25  # голос начинается через 0,25 с
run = json.load(open(sys.argv[1], encoding='utf-8'))
voice, out = sys.argv[2], sys.argv[3]
norm = lambda w: re.sub(r'[^\w-]', '', w.lower().replace('ё', 'е'))

ws = []
for w, a, b in run['words']:
    if w.startswith('[') or w.endswith(']'): continue
    if w in ('—', '–') and ws: ws[-1][0] += ' —'; ws[-1][2] = b + OFF; continue
    ws.append([w, round(a + OFF, 3), round(b + OFF, 3)])

# фразы: до точки, вопроса, восклицания, многоточия или двоеточия
keys = {norm(k) for k in run.get('keys', [])}
subs, cur = [], []
for w in ws:
    cur.append(w)
    if re.search(r'[.?!…:]\s*—?$', w[0]):
        subs.append(cur); cur = []
if cur: subs.append(cur)
subs = [{'w': [[w, a] for w, a, _ in s], 'keys': [i for i, (w, _, _) in enumerate(s) if norm(w) in keys]} for s in subs]

anchors = {}
for name, word in (run.get('anchors') or {}).items():
    nth = 1
    if '#' in word: word, nth = word.split('#'); nth = int(nth)
    hits = [w for w in ws if norm(w[0]) == norm(word)]
    if len(hits) >= nth: anchors[name] = hits[nth - 1][1]
    else: print('нет слова для', name, word, file=sys.stderr)

speech_end = ws[-1][2]
outro = round(speech_end + 0.7, 3)
total = round(outro + 2.3, 3)
n = int(total * FPS) + 1

# рот: громкость голоса по кадрам (или по словам, если голоса нет)
env = np.zeros(n)
if os.path.exists(voice):
    w = wave.open(voice); sr = w.getframerate(); a = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768
    if w.getnchannels() == 2: a = a.reshape(-1, 2).mean(1)
    hop = sr // FPS
    for i in range(n):
        j = int((i / FPS - OFF) * sr)
        if j < 0 or j >= len(a): continue
        seg = a[max(0, j - hop // 2): j + hop // 2]
        env[i] = np.sqrt((seg ** 2).mean()) if len(seg) else 0
    ref = np.percentile(env[env > 0], 92) if (env > 0).any() else 1
    env = np.clip(env / max(ref, 1e-6), 0, 1)
    env = np.where(env < 0.12, 0, env)
else:
    for wd, a, b in ws:
        syl = max(1, len(re.findall(r'[аеёиоуыэюяaeiou0-9]', wd.lower())))
        for i in range(int(a * FPS), int(b * FPS) + 1):
            if i < n: env[i] = max(env[i], 0.45 + 0.45 * abs(np.sin(np.pi * syl * (i / FPS - a) / max(0.05, b - a))))
# мягче: открытие быстро, закрытие чуть медленнее
sm = np.zeros(n); v = 0.0
for i in range(n):
    v = v + (env[i] - v) * (0.65 if env[i] > v else 0.4); sm[i] = v

job = {'template': 'mascot/scene.html', 'lang': run.get('lang', 'ru'), 'tagline': run.get('tagline', 'ИИ-агенты для торговли золотом'),
       'disclaimer': run.get('disclaimer', ''), 'subs': subs, 'T': anchors, 'mouth': [round(float(x), 3) for x in sm],
       'speech_end': speech_end, 'outro': outro, 'total': total,
       # для sfx.py: «вжух» на сменах сцен и мягкие удары на действиях
       'scenes': [{'type': 'chain', 'start': round(anchors.get(s, 0) - 0.12, 3), 'beats': [anchors[b] for b in bs if b in anchors]}
                  for s, bs in run.get('scenes', [])]}
for i, s in enumerate(job['scenes']):
    s['end'] = job['scenes'][i + 1]['start'] if i + 1 < len(job['scenes']) else outro
json.dump(job, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print('job:', len(subs), 'фраз,', len(anchors), 'меток, длина', total, 'с')
