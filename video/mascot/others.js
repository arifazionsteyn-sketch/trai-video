// Талисман TRAI — другие направления, кроме слитка (владелец 10.12: «нравится второй [слиток с узлами], но есть варианты кроме слитка?»).
// Тот же серьёзный стиль, что у слитка: металл с бликами, гравировка, без мультяшных рук и ног; ладони — парящие узлы знака TRAI.
//   orb    — «Узел»: золотой шар — большой нижний узел знака TRAI — с двумя узлами-спутниками на тонких нитях сети
//   coin   — «Монета»: золотая монета TRAI в 3/4, с гуртом и надписью по кругу
//   candle — «Свеча»: стеклянная свеча графика; зелёная, когда рад или уверен, красная, когда тревожится
//   holo   — «Голо-ИИ»: шар-сетка из золотых линий (как голограмма), глаза светятся внутри
// otherMascot(kind, pose, { id, w, h }) → строка <svg>. Позы: point, wow, think, happy, worry.

const G = { hi: '#FFF4D6', a: '#F6E1A6', b: '#E6C377', c: '#CFA251', d: '#B0823A', e: '#8A6226', f: '#5E4116' };
const ENG = '#4A3210';
const UP = '46,152,115', DOWN = '176,77,85';

function defs(id) {
  return `<defs>
  <radialGradient id="${id}orb" cx=".36" cy=".3" r=".8"><stop offset="0" stop-color="${G.hi}"/><stop offset=".3" stop-color="${G.a}"/><stop offset=".62" stop-color="${G.c}"/><stop offset=".9" stop-color="${G.e}"/><stop offset="1" stop-color="${G.f}"/></radialGradient>
  <radialGradient id="${id}node" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#FFF6DC"/><stop offset=".5" stop-color="${G.b}"/><stop offset="1" stop-color="${G.d}"/></radialGradient>
  <radialGradient id="${id}eye" cx=".45" cy=".35" r=".7"><stop offset="0" stop-color="#2A1C07"/><stop offset="1" stop-color="${ENG}"/></radialGradient>
  <linearGradient id="${id}coin" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${G.a}"/><stop offset=".4" stop-color="${G.b}"/><stop offset=".55" stop-color="${G.hi}"/><stop offset=".72" stop-color="${G.b}"/><stop offset="1" stop-color="${G.d}"/></linearGradient>
  <linearGradient id="${id}edge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${G.e}"/><stop offset=".5" stop-color="${G.c}"/><stop offset="1" stop-color="${G.f}"/></linearGradient>
  <linearGradient id="${id}glassU" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="rgb(${UP})" stop-opacity=".95"/><stop offset=".45" stop-color="#5FC79F"/><stop offset="1" stop-color="#1D6B50"/></linearGradient>
  <linearGradient id="${id}glassD" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="rgb(${DOWN})" stop-opacity=".95"/><stop offset=".45" stop-color="#D47A82"/><stop offset="1" stop-color="#7C2F37"/></linearGradient>
  <radialGradient id="${id}holo" cx=".5" cy=".45" r=".55"><stop offset="0" stop-color="rgba(214,179,112,.22)"/><stop offset="1" stop-color="rgba(214,179,112,0)"/></radialGradient>
  <filter id="${id}glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="${id}soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.4"/></filter>
</defs>`;
}

// ---------- общие детали ----------
function engEye(id, cx, cy, rx, ry, look = [0, 0], lid = 0, rot = 0, lidCol = G.c) {
  return `<g transform="rotate(${rot} ${cx} ${cy})"><ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="url(#${id}eye)"/>
    <path d="M${cx - rx + 1} ${cy + 2}A${rx - 1} ${ry - 1} 0 0 0 ${cx + rx - 1} ${cy + 2}" stroke="${G.hi}" stroke-opacity=".55" stroke-width="1.3" fill="none"/>
    <circle cx="${cx - rx * .3 + look[0]}" cy="${cy - ry * .35 + look[1]}" r="${Math.max(1.6, rx * .28)}" fill="#FFF3D0" opacity=".9"/>
    ${lid ? `<path d="M${cx - rx - 1} ${cy - ry - 1}H${cx + rx + 1}V${cy - ry + ry * 2 * lid}H${cx - rx - 1}Z" fill="${lidCol}"/><path d="M${cx - rx} ${cy - ry + ry * 2 * lid}H${cx + rx}" stroke="${ENG}" stroke-width="2.2" stroke-linecap="round"/>` : ''}</g>`;
}
const engArc = (x, y, w) => `<path d="M${x - w} ${y}q${w} ${-w * 1.1} ${w * 2} 0" stroke="${ENG}" stroke-width="4.2" stroke-linecap="round" fill="none"/>`;
const brow = (x1, y1, x2, y2) => `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${ENG}" stroke-width="3" stroke-linecap="round" opacity=".85"/>`;
// Выгравированное лицо с центром (cx, cy); s — масштаб
function engFace(id, pose, cx, cy, s = 1, lidCol) {
  const L = cx - 19 * s, R = cx + 19 * s, f = (n) => n * s;
  const mouth = { point: `<path d="M${cx - f(8)} ${cy + f(22)}q${f(8)} ${f(5)} ${f(16)} 0" stroke="${ENG}" stroke-width="3.4" stroke-linecap="round" fill="none"/>`,
    wow: `<ellipse cx="${cx}" cy="${cy + f(24)}" rx="${f(5)}" ry="${f(6)}" fill="url(#${id}eye)"/>`,
    think: `<path d="M${cx - f(6)} ${cy + f(24)}h${f(13)}" stroke="${ENG}" stroke-width="3.4" stroke-linecap="round"/>`,
    happy: `<path d="M${cx - f(12)} ${cy + f(18)}q${f(12)} ${f(12)} ${f(24)} 0" stroke="${ENG}" stroke-width="3.6" stroke-linecap="round" fill="none"/>`,
    worry: `<path d="M${cx - f(10)} ${cy + f(26)}q${f(5)} ${-f(5)} ${f(10)} 0t${f(10)} 0" stroke="${ENG}" stroke-width="3.2" stroke-linecap="round" fill="none"/>` }[pose];
  const eyes = {
    point: engEye(id, L, cy, f(8), f(10), [f(2), 0]) + engEye(id, R, cy, f(8), f(10), [f(2), 0]),
    wow: engEye(id, L, cy - f(3), f(9.5), f(11.5)) + engEye(id, R, cy - f(3), f(9.5), f(11.5)) + brow(L - f(9), cy - f(22), L + f(7), cy - f(24)) + brow(R - f(7), cy - f(24), R + f(9), cy - f(22)),
    think: engEye(id, L, cy, f(8), f(9), [-f(2), -f(2)], .42, 0, lidCol) + engEye(id, R, cy, f(8), f(9), [-f(2), -f(2)], .42, 0, lidCol) + brow(L - f(9), cy - f(14), L + f(7), cy - f(17)),
    happy: engArc(L, cy + f(2), f(9)) + engArc(R, cy + f(2), f(9)),
    worry: engEye(id, L, cy + f(2), f(7.5), f(9.5), [0, 1], 0, 10) + engEye(id, R, cy + f(2), f(7.5), f(9.5), [0, 1], 0, -10) + brow(L - f(9), cy - f(11), L + f(7), cy - f(17)) + brow(R + f(9), cy - f(11), R - f(7), cy - f(17)),
  }[pose];
  return eyes + mouth;
}
// Светящиеся глаза (как у экрана агента)
function ledFace(pose, cx, cy, col = G.a, s = 1) {
  const L = cx - 19 * s, R = cx + 19 * s, f = n => n * s;
  return {
    point: `<rect x="${L - f(6.5)}" y="${cy - f(9)}" width="${f(13)}" height="${f(18)}" rx="${f(6.5)}" fill="${col}"/><rect x="${R - f(6.5)}" y="${cy - f(9)}" width="${f(13)}" height="${f(18)}" rx="${f(6.5)}" fill="${col}"/>`,
    wow: `<circle cx="${L}" cy="${cy}" r="${f(9)}" fill="none" stroke="${col}" stroke-width="${f(4)}"/><circle cx="${R}" cy="${cy}" r="${f(9)}" fill="none" stroke="${col}" stroke-width="${f(4)}"/>`,
    think: `<path d="M${L - f(8.5)} ${cy - f(2)}h${f(17)}v${f(3)}a${f(8.5)} ${f(8.5)} 0 0 1 ${-f(17)} 0z" fill="${col}"/><path d="M${R - f(8.5)} ${cy - f(2)}h${f(17)}v${f(3)}a${f(8.5)} ${f(8.5)} 0 0 1 ${-f(17)} 0z" fill="${col}"/>`,
    happy: `<path d="M${L - f(9)} ${cy + f(4)}q${f(9)} ${-f(12)} ${f(18)} 0M${R - f(9)} ${cy + f(4)}q${f(9)} ${-f(12)} ${f(18)} 0" stroke="${col}" stroke-width="${f(4.5)}" stroke-linecap="round" fill="none"/>`,
    worry: `<rect x="${L - f(6)}" y="${cy - f(8)}" width="${f(12)}" height="${f(16)}" rx="${f(6)}" fill="${col}" transform="rotate(12 ${L} ${cy})"/><rect x="${R - f(6)}" y="${cy - f(8)}" width="${f(12)}" height="${f(16)}" rx="${f(6)}" fill="${col}" transform="rotate(-12 ${R} ${cy})"/>`,
  }[pose];
}
const node = (id, x, y, r = 9) => `<circle cx="${x}" cy="${y + 2}" r="${r}" fill="#000" opacity=".25" filter="url(#${id}soft)"/><circle cx="${x}" cy="${y}" r="${r}" fill="url(#${id}node)"/><circle cx="${x}" cy="${y}" r="${r - .8}" fill="none" stroke="#FFF3D3" stroke-opacity=".4" stroke-width="1.1"/>`;
const HANDS = { point: [[40, 200], [214, 118]], wow: [[34, 110], [206, 102]], think: [[42, 204], [88, 196]], happy: [[32, 88], [208, 82]], worry: [[104, 232], [136, 232]] };
const hands = (id, pose, tether) => HANDS[pose].map(([x, y]) => (tether ? `<path d="M${x} ${y}L${tether[0]} ${tether[1]}" stroke="${G.b}" stroke-opacity=".28" stroke-width="1.4" stroke-dasharray="2 4"/>` : '') + node(id, x, y)).join('') + (pose === 'point' ? `<path d="M222 110l10-6M224 119h11M222 128l10 6" stroke="${G.b}" stroke-width="2.2" stroke-linecap="round" opacity=".8"/>` : '');
const dust = pts => pts.map(([x, y, r]) => `<path d="M${x} ${y - r}L${x + r * .3} ${y - r * .3}L${x + r} ${y}L${x + r * .3} ${y + r * .3}L${x} ${y + r}L${x - r * .3} ${y + r * .3}L${x - r} ${y}L${x - r * .3} ${y - r * .3}Z" fill="${G.a}" opacity=".9"/>`).join('');
const thinkDots = (x, y) => `<g fill="${G.b}" opacity=".85"><circle cx="${x}" cy="${y}" r="2.6"/><circle cx="${x + 10}" cy="${y - 7}" r="3.6"/><circle cx="${x + 23}" cy="${y - 16}" r="4.8"/></g>`;
const drop = (x, y) => `<path d="M${x} ${y - 9}C${x + 6} ${y - 1} ${x + 7} ${y + 3} ${x} ${y + 7}C${x - 7} ${y + 3} ${x - 6} ${y - 1} ${x} ${y - 9}Z" fill="#7DA3C7" opacity=".85"/>`;
const extra = pose => ({ point: '', wow: dust([[58, 66, 7], [188, 54, 9], [206, 150, 5]]), think: thinkDots(182, 58), happy: dust([[54, 72, 6], [196, 60, 7]]), worry: drop(196, 86) }[pose]);
const tiltOf = pose => ({ point: 'rotate(4 120 145)', wow: 'translate(0 -6)', think: 'rotate(-5 120 145)', happy: 'translate(0 -10) rotate(-2 120 145)', worry: 'translate(2 4) scale(.98)' }[pose]);
const shadow = (pose, w = 62) => `<ellipse cx="120" cy="252" rx="${pose === 'happy' ? w - 10 : w}" ry="7" fill="#000" opacity="${pose === 'happy' ? .32 : .45}"/>`;

// ---------- «Узел» ----------
function orb(id, pose) {
  return `${shadow(pose, 56)}${hands(id, pose, [120, 140])}<g transform="${tiltOf(pose)}">
    <circle cx="120" cy="140" r="66" fill="url(#${id}orb)"/>
    <circle cx="120" cy="140" r="65" fill="none" stroke="#FFF3D3" stroke-opacity=".35" stroke-width="1.6"/>
    <ellipse cx="94" cy="104" rx="22" ry="12" transform="rotate(-28 94 104)" fill="#fff" opacity=".35"/>
    <path d="M70 176q50 30 100 0" stroke="${G.f}" stroke-opacity=".25" stroke-width="6" fill="none" stroke-linecap="round"/>
    ${engFace(id, pose, 120, 136, 1.05, G.b)}</g>${extra(pose)}`;
}
// ---------- «Монета» ----------
function coin(id, pose) {
  const reed = Array.from({ length: 22 }, (_, i) => { const a = -Math.PI / 2 + (i / 21) * Math.PI, x = 120 + Math.cos(a) * 66 + 9, y = 140 + Math.sin(a) * 76; return `<path d="M${x} ${y - 1.5}h5" stroke="${G.f}" stroke-opacity=".45" stroke-width="1.6"/>`; }).join('');
  return `${shadow(pose, 58)}${hands(id, pose)}<g transform="${tiltOf(pose)}">
    <ellipse cx="129" cy="140" rx="64" ry="76" fill="url(#${id}edge)"/>${reed}
    <ellipse cx="120" cy="140" rx="64" ry="76" fill="url(#${id}coin)"/>
    <ellipse cx="120" cy="140" rx="56" ry="67" fill="none" stroke="${G.d}" stroke-width="2" opacity=".8"/>
    <ellipse cx="120" cy="140" rx="63" ry="75" fill="none" stroke="#FFF8E6" stroke-opacity=".55" stroke-width="1.4"/>
    <path id="${id}arc" d="M78 140A42 54 0 0 1 162 140" fill="none"/>
    <text font-family="Inter, sans-serif" font-weight="700" font-size="10" letter-spacing="3.5" fill="${G.e}"><textPath href="#${id}arc" startOffset="50%" text-anchor="middle">TRAI · AGENT</textPath></text>
    <text x="120" y="194" text-anchor="middle" font-family="Inter, sans-serif" font-weight="600" font-size="7" letter-spacing="1.6" fill="${G.e}" opacity=".75">999.9</text>
    <path d="M84 96Q76 140 88 182" stroke="#fff" stroke-opacity=".3" stroke-width="5" stroke-linecap="round" fill="none"/>
    ${engFace(id, pose, 120, 142, 1, G.b)}</g>${extra(pose)}`;
}
// ---------- «Свеча» ----------
function candle(id, pose) {
  const down = pose === 'worry', glass = down ? `${id}glassD` : `${id}glassU`, rgb = down ? DOWN : UP;
  return `${shadow(pose, 48)}${hands(id, pose)}<g transform="${tiltOf(pose)}">
    <path d="M120 40V92M120 196V236" stroke="rgb(${rgb})" stroke-width="4" stroke-linecap="round"/>
    ${node(id, 120, 38, 8)}${node(id, 120, 238, 8)}
    <rect x="86" y="88" width="68" height="112" rx="16" fill="url(#${glass})"/>
    <rect x="86" y="88" width="68" height="112" rx="16" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="1.4"/>
    <path d="M96 98V188" stroke="#fff" stroke-opacity=".32" stroke-width="5" stroke-linecap="round"/>
    <rect x="96" y="118" width="48" height="40" rx="12" fill="#06110D" opacity="${down ? .0 : .0}"/>
    <g filter="url(#${id}glow)">${ledFace(pose, 120, 138, '#F4F1EA', .82)}</g></g>${extra(pose)}`;
}
// ---------- «Голо-ИИ» ----------
function holo(id, pose) {
  const r = 64, cx = 120, cy = 140;
  const lat = [-.66, -.33, 0, .33, .66].map(k => { const y = cy + k * r, w = Math.sqrt(1 - k * k) * r; return `<ellipse cx="${cx}" cy="${y}" rx="${w}" ry="${w * .22}" fill="none" stroke="${G.b}" stroke-opacity="${k === 0 ? .55 : .32}" stroke-width="1.2"/>`; }).join('');
  const lon = [.2, .55, .85].map(k => `<ellipse cx="${cx}" cy="${cy}" rx="${r * k}" ry="${r}" fill="none" stroke="${G.b}" stroke-opacity=".3" stroke-width="1.2"/>`).join('');
  const pts = [[cx - 46, cy - 30], [cx + 52, cy - 20], [cx - 30, cy + 48], [cx + 34, cy + 50], [cx, cy - r]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="3.2" fill="${G.a}" filter="url(#${id}glow)"/>`).join('');
  return `${shadow(pose, 50)}${hands(id, pose, [cx, cy])}<g transform="${tiltOf(pose)}">
    <circle cx="${cx}" cy="${cy}" r="${r + 18}" fill="url(#${id}holo)"/>
    <circle cx="${cx}" cy="${cy}" r="${r}" fill="#07080A" opacity=".55"/>
    ${lat}${lon}<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${G.b}" stroke-opacity=".7" stroke-width="1.6"/>${pts}
    <g filter="url(#${id}glow)">${ledFace(pose, cx, cy - 2, G.a, .95)}</g></g>${extra(pose)}`;
}

export const OTHER_POSES = ['point', 'wow', 'think', 'happy', 'worry'];
export const OTHER_KINDS = { orb, coin, candle, holo };
let seq = 0;
export function otherMascot(kind, pose, o = {}) {
  const id = o.id || `o${++seq}`, fn = OTHER_KINDS[kind] || orb;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280" width="${o.w || 240}" height="${o.h || 280}">${defs(id)}${fn(id, OTHER_POSES.includes(pose) ? pose : 'point')}</svg>`;
}
