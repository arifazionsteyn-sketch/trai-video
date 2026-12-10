// Талисман TRAI — «Слиток с узлами», доработанный (владелец 11.12: «первое [слиток с узлами] нужно как-то дорисовать»).
// Что добавлено к эскизу: скруглённые фаски по краям, отражение тёмного «горизонта» в металле, шлифовка, клеймо в перспективе
// на верхней грани (TRAI, проба, номер), гравировка на лицевой грани, глаза с веками и ободком гравировки, мягкое тёплое
// свечение сзади и отражение на полу, ладони-узлы с нитями сети знака TRAI. Плюс поза «говорит» (рот открыт) — для озвучки.
// slitok(pose, { id, w, h, mouth, lid }) → строка <svg>; позы: point, wow, think, happy, worry, talk. mouth: 0…1 — насколько открыт рот (для речи, в любой позе), lid: 0…1 — веки (моргание).

const G = { hi: '#FFF6DE', a: '#F7E4AE', b: '#E8C77E', c: '#D2A858', d: '#B3873E', e: '#8C6428', f: '#5C3F15', g: '#3A260A' };
const ENG = '#3E2909';

function defs(id) {
  return `<defs>
  <linearGradient id="${id}face" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="${G.a}"/><stop offset=".18" stop-color="${G.b}"/><stop offset=".42" stop-color="${G.c}"/>
    <stop offset=".54" stop-color="${G.e}"/><stop offset=".6" stop-color="${G.c}"/><stop offset=".74" stop-color="${G.b}"/><stop offset="1" stop-color="${G.d}"/></linearGradient>
  <linearGradient id="${id}bevel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${G.hi}"/><stop offset=".5" stop-color="${G.b}"/><stop offset="1" stop-color="${G.e}"/></linearGradient>
  <linearGradient id="${id}top" x1="0" y1="1" x2=".6" y2="0"><stop offset="0" stop-color="${G.hi}"/><stop offset=".5" stop-color="${G.a}"/><stop offset="1" stop-color="${G.c}"/></linearGradient>
  <linearGradient id="${id}side" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${G.c}"/><stop offset=".45" stop-color="${G.e}"/><stop offset="1" stop-color="${G.g}"/></linearGradient>
  <linearGradient id="${id}sheen" x1="0" y1="0" x2="1" y2=".2"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".48" stop-color="#fff" stop-opacity=".42"/><stop offset=".56" stop-color="#fff" stop-opacity=".1"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <linearGradient id="${id}refl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${G.c}" stop-opacity=".32"/><stop offset="1" stop-color="${G.c}" stop-opacity="0"/></linearGradient>
  <radialGradient id="${id}back" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#D6B370" stop-opacity=".22"/><stop offset="1" stop-color="#D6B370" stop-opacity="0"/></radialGradient>
  <radialGradient id="${id}eye" cx=".42" cy=".32" r=".75"><stop offset="0" stop-color="#1E1404"/><stop offset=".7" stop-color="#2E1F07"/><stop offset="1" stop-color="${ENG}"/></radialGradient>
  <radialGradient id="${id}node" cx=".34" cy=".28" r=".8"><stop offset="0" stop-color="#FFF8E4"/><stop offset=".35" stop-color="${G.a}"/><stop offset=".7" stop-color="${G.c}"/><stop offset="1" stop-color="${G.e}"/></radialGradient>
  <pattern id="${id}brush" width="3" height="8" patternUnits="userSpaceOnUse"><path d="M1 0V8" stroke="#fff" stroke-opacity=".07" stroke-width=".6"/></pattern>
  <clipPath id="${id}clipF"><path d="M68 96L172 96L190 218L50 218Z"/></clipPath>
  <filter id="${id}soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="1.6"/></filter>
  <filter id="${id}blur6" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
</defs>`;
}

// ---------- слиток ----------
function ingot(id) {
  return `
  <!-- боковая грань -->
  <path d="M172 96L186 78L204 200L190 218Z" fill="url(#${id}side)"/>
  <path d="M186 78L204 200" stroke="${G.a}" stroke-opacity=".35" stroke-width="1.2"/>
  <!-- лицевая грань: фаска + сама грань + шлифовка + отражение «горизонта» + блик -->
  <path d="M68 96L172 96L190 218L50 218Z" fill="url(#${id}bevel)"/>
  <path d="M73.5 101L166.5 101L183.5 213L56.5 213Z" fill="url(#${id}face)"/>
  <g clip-path="url(#${id}clipF)">
    <rect x="40" y="90" width="160" height="130" fill="url(#${id}brush)"/>
    <path d="M86 101L130 101L112 213L58 213Z" fill="url(#${id}sheen)" opacity=".75"/>
    <path d="M150 101L162 101L176 213L166 213Z" fill="#fff" opacity=".06"/>
  </g>
  <path d="M73.5 101L166.5 101" stroke="#FFF8E6" stroke-opacity=".7" stroke-width="1"/>
  <path d="M56.5 213L183.5 213" stroke="${G.g}" stroke-opacity=".35" stroke-width="1"/>
  <!-- верхняя грань с клеймом в перспективе -->
  <path d="M68 96L172 96L186 78L82 78Z" fill="url(#${id}top)"/>
  <path d="M68 96L172 96L186 78" stroke="#FFFBEF" stroke-opacity=".9" stroke-width="1.4" fill="none" stroke-linejoin="round"/>
  <g transform="matrix(1 0 -0.778 1 82 78)">
    <rect x="22" y="3.2" width="60" height="11.6" rx="2.6" fill="none" stroke="${G.d}" stroke-width="1.1"/>
    <text x="52" y="9.4" text-anchor="middle" dominant-baseline="middle" font-family="Inter, sans-serif" font-weight="800" font-size="7.6" letter-spacing="2.6" fill="${G.e}">TRAI</text>
    <text x="88" y="9.6" dominant-baseline="middle" font-family="Inter, sans-serif" font-weight="600" font-size="4.6" letter-spacing=".6" fill="${G.e}" opacity=".85">999.9</text>
    <text x="5" y="9.6" dominant-baseline="middle" font-family="IBM Plex Mono, monospace" font-weight="500" font-size="4.2" fill="${G.e}" opacity=".75">№0001</text>
  </g>
  <!-- гравировка на лицевой грани: тёмная резьба + светлый край снизу -->
  <g font-family="Inter, sans-serif" font-weight="700" font-size="6.6" letter-spacing="2.2" text-anchor="middle">
    <text x="120.5" y="203.6" fill="#FFF3D3" opacity=".35">FINE GOLD · 999.9</text>
    <text x="120" y="203" fill="${G.f}" opacity=".85">FINE GOLD · 999.9</text>
  </g>`;
}

// ---------- лицо ----------
// Глаз выгравирован: выемка с ободком, светлый край снизу, блик; lid — веко сверху (0…1), rot — наклон
function eye(id, cx, cy, rx, ry, o = {}) {
  const { look = [0, 0], lid = 0, rot = 0 } = o;
  return `<g transform="rotate(${rot} ${cx} ${cy})">
    <ellipse cx="${cx}" cy="${cy}" rx="${rx + 2}" ry="${ry + 2}" fill="${G.e}" opacity=".35"/>
    <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="url(#${id}eye)"/>
    <path d="M${cx - rx + .5} ${cy + 1.5}A${rx - .5} ${ry - .5} 0 0 0 ${cx + rx - .5} ${cy + 1.5}" stroke="${G.hi}" stroke-opacity=".6" stroke-width="1.2" fill="none"/>
    <circle cx="${cx - rx * .32 + look[0]}" cy="${cy - ry * .36 + look[1]}" r="${Math.max(1.8, rx * .3)}" fill="#FFF4D6"/>
    <circle cx="${cx + rx * .3 + look[0]}" cy="${cy + ry * .25 + look[1]}" r="${Math.max(.9, rx * .12)}" fill="#FFF4D6" opacity=".6"/>
    ${lid ? `<path d="M${cx - rx - 2.5} ${cy - ry - 2.5}H${cx + rx + 2.5}V${cy - ry + ry * 2 * lid}Q${cx} ${cy - ry + ry * 2 * lid + 2.5} ${cx - rx - 2.5} ${cy - ry + ry * 2 * lid}Z" fill="${G.c}"/>
      <path d="M${cx - rx - 1} ${cy - ry + ry * 2 * lid}Q${cx} ${cy - ry + ry * 2 * lid + 2.5} ${cx + rx + 1} ${cy - ry + ry * 2 * lid}" stroke="${ENG}" stroke-width="2.2" stroke-linecap="round" fill="none"/>` : ''}
  </g>`;
}
const engLine = (d, w = 3.4) => `<path d="${d}" stroke="#FFF3D3" stroke-opacity=".38" stroke-width="${w * .45}" stroke-linecap="round" fill="none" transform="translate(.6 1.1)"/><path d="${d}" stroke="${ENG}" stroke-width="${w}" stroke-linecap="round" fill="none"/>`;
const smileEye = (x, y, w) => engLine(`M${x - w} ${y}q${w} ${-w * 1.15} ${w * 2} 0`, 4.4);
function mouthOpen(id, cx, cy, k) { // k 0…1 — для речи
  const h = 4 + 10 * k, w = 10 + 4 * k;
  return `<path d="M${cx - w} ${cy}Q${cx} ${cy - 2} ${cx + w} ${cy}Q${cx} ${cy + h * 1.6} ${cx - w} ${cy}Z" fill="url(#${id}eye)"/>
    ${k > .35 ? `<ellipse cx="${cx}" cy="${cy + h * .95}" rx="${w * .45}" ry="${h * .28}" fill="#7A4E1C" opacity=".8"/>` : ''}
    <path d="M${cx - w + 1} ${cy + .8}Q${cx} ${cy + h * 1.5} ${cx + w - 1} ${cy + .8}" stroke="${G.hi}" stroke-opacity=".45" stroke-width="1" fill="none"/>`;
}
// Лицо = глаза (поза) + рот. o.mouth — число 0…1: рот «говорит» в любой позе (для ролика); o.lid 0…1 — моргание.
function face(id, pose, mouthK, lid = 0) {
  const L = 100, R = 140, Y = 146, talking = typeof mouthK === 'number' && pose !== 'talk';
  const lidOf = base => Math.max(base, lid);
  let eyes, mouth;
  switch (pose) {
    case 'wow': eyes = eye(id, L, Y - 3, 9.5, 12, { lid: lidOf(0) }) + eye(id, R, Y - 3, 9.5, 12, { lid: lidOf(0) }) + engLine('M90 125l16-3', 3) + engLine('M134 122l16 3', 3); mouth = mouthOpen(id, 120, 172, .75); break;
    case 'think': eyes = eye(id, L, Y, 8, 9.5, { look: [-2.5, -2.5], lid: lidOf(.45) }) + eye(id, R, Y, 8, 9.5, { look: [-2.5, -2.5], lid: lidOf(.45) }) + engLine('M91 131l16-4', 3) + engLine('M134 131l14 1', 3); mouth = engLine('M113 172h13', 3.2); break;
    case 'happy': eyes = smileEye(L, Y + 2, 9.5) + smileEye(R, Y + 2, 9.5) + `<ellipse cx="86" cy="163" rx="7" ry="3.5" fill="#F0A070" opacity=".18"/><ellipse cx="154" cy="163" rx="7" ry="3.5" fill="#F0A070" opacity=".18"/>`; mouth = engLine('M106 165q14 14 28 0', 3.8); break;
    case 'worry': eyes = eye(id, L, Y + 2, 7.5, 9.5, { look: [0, 1.5], rot: 10, lid: lidOf(0) }) + eye(id, R, Y + 2, 7.5, 9.5, { look: [0, 1.5], rot: -10, lid: lidOf(0) }) + engLine('M90 136l16-6', 3) + engLine('M150 136l-16-6', 3); mouth = engLine('M110 174q5-5 10 0t10 0', 3.2); break;
    case 'talk': eyes = eye(id, L, Y, 8, 10, { look: [1.5, 0], lid: lidOf(0) }) + eye(id, R, Y, 8, 10, { look: [1.5, 0], lid: lidOf(0) }); mouth = mouthOpen(id, 120, 168, mouthK ?? .6); break;
    default: eyes = eye(id, L, Y, 8, 10, { look: [2.5, 0], lid: lidOf(0) }) + eye(id, R, Y, 8, 10, { look: [2.5, 0], lid: lidOf(0) }); mouth = engLine('M111 167q9 6 18 0', 3.4);
  }
  if (talking) mouth = mouthK < .06 ? mouth : mouthOpen(id, 120, pose === 'wow' ? 172 : 168, mouthK);
  return eyes + mouth;
}

// ---------- ладони-узлы и нити сети ----------
const node = (id, x, y, r = 10) => `<circle cx="${x}" cy="${y + 3}" r="${r}" fill="#000" opacity=".3" filter="url(#${id}soft)"/>
  <circle cx="${x}" cy="${y}" r="${r}" fill="url(#${id}node)"/><circle cx="${x}" cy="${y}" r="${r - .8}" fill="none" stroke="#FFF3D3" stroke-opacity=".45" stroke-width="1.1"/>
  <ellipse cx="${x - r * .35}" cy="${y - r * .42}" rx="${r * .32}" ry="${r * .2}" fill="#fff" opacity=".6"/>`;
const HANDS = { point: [[38, 196, 54, 186], [216, 120, 186, 126]], wow: [[30, 108, 64, 118], [210, 100, 180, 112]], think: [[40, 206, 56, 196], [88, 196, 96, 186]], happy: [[30, 86, 66, 104], [210, 80, 178, 98]], worry: [[104, 236, 108, 218], [136, 236, 132, 218]], talk: [[34, 170, 56, 168], [206, 162, 188, 160]] };
function hands(id, pose) {
  return HANDS[pose].map(([x, y, ax, ay]) => `<path d="M${ax} ${ay}L${x} ${y}" stroke="${G.b}" stroke-opacity=".35" stroke-width="1.3" stroke-dasharray="1.5 3.5" stroke-linecap="round"/>${node(id, x, y)}`).join('')
    + (pose === 'point' ? `<g stroke="${G.b}" stroke-width="2.2" stroke-linecap="round" opacity=".85"><path d="M229 110l9-6M231 120h11M229 130l9 6"/></g>` : '');
}

// ---------- эффекты ----------
const sparkle = (x, y, r, o = .95) => `<path d="M${x} ${y - r}C${x + r * .12} ${y - r * .12} ${x + r * .12} ${y - r * .12} ${x + r} ${y}C${x + r * .12} ${y + r * .12} ${x + r * .12} ${y + r * .12} ${x} ${y + r}C${x - r * .12} ${y + r * .12} ${x - r * .12} ${y + r * .12} ${x - r} ${y}C${x - r * .12} ${y - r * .12} ${x - r * .12} ${y - r * .12} ${x} ${y - r}Z" fill="${G.hi}" opacity="${o}"/>`;
const thinkDots = (x, y) => `<g fill="${G.b}"><circle cx="${x}" cy="${y}" r="2.6" opacity=".7"/><circle cx="${x + 10}" cy="${y - 7}" r="3.6" opacity=".8"/><circle cx="${x + 23}" cy="${y - 16}" r="4.8" opacity=".9"/></g>`;
const drop = (x, y) => `<path d="M${x} ${y - 10}C${x + 6.5} ${y - 1} ${x + 7.5} ${y + 3} ${x} ${y + 8}C${x - 7.5} ${y + 3} ${x - 6.5} ${y - 1} ${x} ${y - 10}Z" fill="#8FB4D6" opacity=".9"/><ellipse cx="${x - 2}" cy="${y}" rx="1.5" ry="2.5" fill="#fff" opacity=".6"/>`;
const EXTRA = { point: '', wow: sparkle(56, 64, 8) + sparkle(190, 50, 10) + sparkle(212, 152, 5, .7), think: thinkDots(186, 58), happy: sparkle(50, 72, 7) + sparkle(198, 58, 8) + sparkle(120, 36, 5, .7), worry: drop(200, 88), talk: '' };
const POSE = { point: 'rotate(4 120 150)', wow: 'translate(0 -6)', think: 'rotate(-5 120 150)', happy: 'translate(0 -10) rotate(-2 120 150)', worry: 'translate(2 4) scale(.98)', talk: 'rotate(1.5 120 150)' };

export const SLITOK_POSES = ['point', 'wow', 'think', 'happy', 'worry', 'talk'];
export const SLITOK_RU = { point: 'показывает', wow: 'удивлён', think: 'думает', happy: 'радуется', worry: 'тревожится', talk: 'говорит' };
let seq = 0;
export function slitok(pose, o = {}) {
  const id = o.id || `s${++seq}`, p = SLITOK_POSES.includes(pose) ? pose : 'point', lifted = p === 'happy';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280" width="${o.w || 240}" height="${o.h || 280}">${defs(id)}
  <ellipse cx="120" cy="150" rx="112" ry="104" fill="url(#${id}back)"/>
  <path d="M50 224L190 224L180 250L60 250Z" fill="url(#${id}refl)" opacity="${lifted ? .25 : .45}"/>
  <ellipse cx="120" cy="226" rx="${lifted ? 58 : 70}" ry="6" fill="#000" opacity="${lifted ? .35 : .55}" filter="url(#${id}soft)"/>
  ${hands(id, p)}
  <g transform="${POSE[p]}">${ingot(id)}${face(id, p, o.mouth, o.lid || 0)}</g>
  ${EXTRA[p]}
</svg>`;
}
