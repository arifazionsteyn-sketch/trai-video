# Ролик «разбор стратегии» (формат как у FLOWREAD): run.json → job.json для strategy/scene.html.
# python3 build.py run.json job.json [words.json]
#   words.json — время слов из ElevenLabs [[слово, начало, конец], …]; без него время прикидывается по длине фраз
#   (черновик для просмотра картинки до трат на голос).
import json, re, sys
OFF, CPS, GAP = 0.3, 14.5, 0.38   # голос с 0,3 с; черновик: 14,5 знака в секунду и пауза между фразами
run = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]
norm = lambda w: re.sub(r'[^\w-]', '', w.lower().replace('ё', 'е'))
keys = {norm(k) for k in run.get('keys', [])}
phr = []
if len(sys.argv) > 3:
    words = [w for w in json.load(open(sys.argv[3], encoding='utf-8')) if not (w[0].startswith('[') or w[0].endswith(']'))]
    k = 0
    for p in run['phrases']:
        n = len(p.split(' ')); ws = words[k:k + n]; k += n
        phr.append({'text': p, 'w': [[w, round(a + OFF, 3)] for w, a, _ in ws], 't0': round(ws[0][1] + OFF, 3), 't1': round(ws[-1][2] + OFF, 3)})
else:
    t = OFF
    for p in run['phrases']:
        ws = p.split(' '); d = len(p) / CPS; acc = 0; wt = []
        for w in ws: wt.append([w, round(t + acc / len(p) * d, 3)]); acc += len(w) + 1
        phr.append({'text': p, 'w': wt, 't0': round(t, 3), 't1': round(t + d, 3)}); t += d + GAP
for p in phr: p['keys'] = [i for i, (w, _) in enumerate(p['w']) if norm(w) in keys]
outro = round(phr[-1]['t1'] + 0.8, 3)
job = {'template': 'strategy/scene.html', 'lang': run['lang'], 'title': run['title'], 'steps': run['steps'], 'phrases': phr, 'outro': outro, 'total': round(outro + 2.4, 3)}
json.dump(job, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print('фраз', len(phr), '· длина', job['total'], 'с')
