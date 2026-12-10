// Талисман «Слиток» — серьёзнее и дороже, чем первый эскиз (владелец 10.12: «нравится слиток, но чуть мультяшно»).
// Четыре варианта на выбор, все — вектор SVG в цветах «Обсидиан»:
//   cast   — «Литой слиток»: настоящая форма слитка, металл с бликами, клеймо на верхней грани, глаза выгравированы; без рук и ног
//   hands  — «Слиток с узлами»: тот же слиток + парящие ладони-узлы из знака TRAI (жесты без мультяшных рук)
//   visor  — «Слиток-агент»: на лицевой грани тёмное стекло-экран, глаза светятся, как у ИИ-агента
//   minted — «Чеканный слиток»: вертикальный чеканный слиток (как в банке), глаза — верхние узлы знака TRAI
// barMascot(variant, pose, { id, w, h }) → строка <svg>. Позы: point, wow, think, happy, worry.

const GOLD = { hi: '#FFF4D6', a: '#F6E1A6', b: '#E6C377', c: '#CFA251', d: '#B0823A', e: '#8A6226', f: '#5E4116' };
const ENG = '#4A3210'; // гравировка

function defs(id) {
  return `<defs>
  <linearGradient id="${id}front" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="${GOLD.a}"/><stop offset=".22" stop-color="${GOLD.b}"/><stop offset=".48" stop-color="${GOLD.c}"/>
    <stop offset=".62" stop-color="${GOLD.b}"/><stop offset=".8" stop-color="${GOLD.d}"/><stop offset="1" stop-color="${GOLD.e}"/></linearGradient>
  <linearGradient id="${id}top" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${GOLD.hi}"/><stop offset=".55" stop-color="${GOLD.a}"/><stop offset="1" stop-color="${GOLD.b}"/></linearGradient>
  <linearGradient id="${id}side" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${GOLD.d}"/><stop offset=".55" stop-color="${GOLD.e}"/><stop offset="1" stop-color="${GOLD.f}"/></linearGradient>
  <linearGradient id="${id}sheen" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".38"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <radialGradient id="${id}eye" cx=".45" cy=".35" r=".7"><stop offset="0" stop-color="#2A1C07"/><stop offset="1" stop-color="${ENG}"/></radialGradient>
  <radialGradient id="${id}node" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="#FFF6DC"/><stop offset=".5" stop-color="${GOLD.b}"/><stop offset="1" stop-color="${GOLD.d}"/></radialGradient>
  <linearGradient id="${id}mint" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${GOLD.a}"/><stop offset=".35" stop-color="${GOLD.b}"/><stop offset=".55" stop-color="${GOLD.hi}"/><stop offset=".7" stop-color="${GOLD.b}"/><stop offset="1" stop-color="${GOLD.d}"/></linearGradient>
  <radialGradient id="${id}field" cx=".5" cy=".45" r=".62"><stop offset="0" stop-color="#8E6A2E"/><stop offset="1" stop-color="#5E4116"/></radialGradient>
  <linearGradient id="${id}glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#14171C"/><stop offset="1" stop-color="#050608"/></linearGradient>
  <filter id="${id}glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="${id}soft" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="1.4"/></filter>
</defs>`;
}

// Слиток в 3/4: лицевая грань-трапеция, верхняя грань с клеймом, правая боковая грань; фаски светлее, низ темнее
function ingot(id, stamp = true) {
  return `
  <path d="M84 82L182 82L198 196L184 214L168 100Z" fill="url(#${id}side)"/>
  <path d="M72 100L168 100L184 214L56 214Z" fill="url(#${id}front)"/>
  <path d="M72 100L168 100L182 82L84 82Z" fill="url(#${id}top)"/>
  <path d="M168 100L184 214" stroke="${GOLD.hi}" stroke-opacity=".5" stroke-width="1.4"/>
  <path d="M72 100L168 100L182 82" stroke="#FFF8E6" stroke-opacity=".85" stroke-width="1.6" fill="none" stroke-linejoin="round"/>
  <path d="M56 214L184 214L198 196" stroke="${GOLD.f}" stroke-opacity=".7" stroke-width="1.6" fill="none"/>
  <path d="M74 106L64 206" stroke="#fff" stroke-opacity=".28" stroke-width="5" stroke-linecap="round"/>
  <path d="M96 100L138 100L130 214L70 214Z" fill="url(#${id}sheen)" opacity=".55"/>
  ${stamp ? `<g transform="translate(127 91) skewX(-34) scale(1 .62)">
    <rect x="-34" y="-11" width="68" height="22" rx="4" fill="none" stroke="${GOLD.d}" stroke-width="1.6" opacity=".8"/>
    <text x="0" y="1" text-anchor="middle" dominant-baseline="middle" font-family="Inter, sans-serif" font-weight="700" font-size="11" letter-spacing="3" fill="${GOLD.e}">TRAI</text>
  </g>` : ''}
  <text x="122" y="200" text-anchor="middle" font-family="Inter, sans-serif" font-weight="600" font-size="7" letter-spacing="1.6" fill="${GOLD.e}" opacity=".7">FINE GOLD 999.9</text>`;
}

// Выгравированные глаза: тёмная выемка, светлый край снизу (как резьба по металлу), блик
function engEye(id, cx, cy, rx, ry, look = [0, 0], lid = 0, rot = 0) {
  const g = `<g transform="rotate(${rot} ${cx} ${cy})">
    <ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="url(#${id}eye)"/>
    <path d="M${cx - rx + 1} ${cy + 2}A${rx - 1} ${ry - 1} 0 0 0 ${cx + rx - 1} ${cy + 2}" stroke="${GOLD.hi}" stroke-opacity=".55" stroke-width="1.3" fill="none"/>
    <circle cx="${cx - rx * .3 + look[0]}" cy="${cy - ry * .35 + look[1]}" r="${Math.max(1.6, rx * .28)}" fill="#FFF3D0" opacity=".9"/>
    ${lid ? `<path d="M${cx - rx - 1} ${cy - ry - 1}H${cx + rx + 1}V${cy - ry + ry * 2 * lid}H${cx - rx - 1}Z" fill="${GOLD.c}"/><path d="M${cx - rx} ${cy - ry + ry * 2 * lid}H${cx + rx}" stroke="${ENG}" stroke-width="2.2" stroke-linecap="round"/>` : ''}
  </g>`;
  return g;
}
const engArc = (x, y, w, up = true) => `<path d="M${x - w} ${y}q${w} ${up ? -w * 1.1 : w * 1.1} ${w * 2} 0" stroke="${ENG}" stroke-width="4.2" stroke-linecap="round" fill="none"/><path d="M${x - w} ${y + 1.6}q${w} ${up ? -w * 1.1 : w * 1.1} ${w * 2} 0" stroke="${GOLD.hi}" stroke-opacity=".45" stroke-width="1.2" fill="none"/>`;
const brow = (x1, y1, x2, y2) => `<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${ENG}" stroke-width="3" stroke-linecap="round" opacity=".85"/>`;

// Лицо на лицевой грани (центр примерно 120,150)
function engFace(id, pose, mouth = false) {
  switch (pose) {
    case 'wow': return engEye(id, 101, 146, 9.5, 11.5) + engEye(id, 139, 146, 9.5, 11.5) + brow(92, 128, 108, 126) + brow(132, 126, 148, 128) + (mouth ? `<ellipse cx="120" cy="174" rx="5" ry="6" fill="url(#${id}eye)"/>` : '');
    case 'think': return engEye(id, 101, 150, 8, 9, [-2, -2], .42) + engEye(id, 139, 150, 8, 9, [-2, -2], .42) + brow(92, 136, 108, 133) + (mouth ? `<path d="M112 174h14" stroke="${ENG}" stroke-width="3.4" stroke-linecap="round"/>` : '');
    case 'happy': return engArc(101, 152, 9) + engArc(139, 152, 9) + (mouth ? `<path d="M108 168q12 12 24 0" stroke="${ENG}" stroke-width="3.6" stroke-linecap="round" fill="none"/>` : '');
    case 'worry': return engEye(id, 101, 152, 7.5, 9.5, [0, 1], 0, 10) + engEye(id, 139, 152, 7.5, 9.5, [0, 1], 0, -10) + brow(92, 139, 108, 133) + brow(148, 139, 132, 133) + (mouth ? `<path d="M110 176q5-5 10 0t10 0" stroke="${ENG}" stroke-width="3.2" stroke-linecap="round" fill="none"/>` : '');
    default: return engEye(id, 101, 150, 8, 10, [2, 0]) + engEye(id, 139, 150, 8, 10, [2, 0]) + (mouth ? `<path d="M112 170q8 5 16 0" stroke="${ENG}" stroke-width="3.4" stroke-linecap="round" fill="none"/>` : '');
  }
}

// Ладони-узлы из знака TRAI, парят рядом со слитком
const node = (id, x, y, r = 9) => `<circle cx="${x}" cy="${y + 2}" r="${r}" fill="#000" opacity=".25" filter="url(#${id}soft)"/><circle cx="${x}" cy="${y}" r="${r}" fill="url(#${id}node)"/><circle cx="${x}" cy="${y}" r="${r - .8}" fill="none" stroke="#FFF3D3" stroke-opacity=".4" stroke-width="1.1"/>`;
const HANDS = { point: [[44, 196], [214, 120]], wow: [[36, 112], [206, 104]], think: [[44, 200], [86, 190]], happy: [[34, 90], [208, 84]], worry: [[104, 228], [136, 228]] };
const hands = (id, pose) => HANDS[pose].map(([x, y]) => node(id, x, y)).join('') + (pose === 'point' ? `<path d="M222 112l10-6M224 121h11M222 130l10 6" stroke="${GOLD.b}" stroke-width="2.2" stroke-linecap="round" opacity=".8"/>` : '');

// Золотая пыль, мысли, капля — тише, чем в первом эскизе
const dust = (pts) => pts.map(([x, y, r]) => `<path d="M${x} ${y - r}L${x + r * .3} ${y - r * .3}L${x + r} ${y}L${x + r * .3} ${y + r * .3}L${x} ${y + r}L${x - r * .3} ${y + r * .3}L${x - r} ${y}L${x - r * .3} ${y - r * .3}Z" fill="${GOLD.a}" opacity=".9"/>`).join('');
const think = (x, y) => `<g fill="${GOLD.b}" opacity=".85"><circle cx="${x}" cy="${y}" r="2.6"/><circle cx="${x + 10}" cy="${y - 7}" r="3.6"/><circle cx="${x + 23}" cy="${y - 16}" r="4.8"/></g>`;
const drop = (x, y) => `<path d="M${x} ${y - 9}C${x + 6} ${y - 1} ${x + 7} ${y + 3} ${x} ${y + 7}C${x - 7} ${y + 3} ${x - 6} ${y - 1} ${x} ${y - 9}Z" fill="#7DA3C7" opacity=".85"/>`;
const extra = pose => ({ point: '', wow: dust([[60, 70, 7], [188, 58, 9], [204, 150, 5]]), think: think(186, 66), happy: dust([[56, 76, 6], [196, 64, 7]]), worry: drop(196, 92) }[pose]);
const tiltOf = pose => ({ point: 'rotate(4 120 150)', wow: 'translate(0 -6)', think: 'rotate(-5 120 150)', happy: 'translate(0 -10) rotate(-2 120 150)', worry: 'translate(0 4) scale(.98) translate(2 0)' }[pose]);
const shadow = (pose, w = 70) => `<ellipse cx="120" cy="252" rx="${pose === 'happy' ? w - 10 : w}" ry="7" fill="#000" opacity="${pose === 'happy' ? .32 : .45}"/>`;

// ---------- варианты ----------
function cast(id, pose) {
  return `${shadow(pose)}<g transform="${tiltOf(pose)}">${ingot(id)}${engFace(id, pose)}</g>${extra(pose)}`;
}
function withHands(id, pose) {
  return `${shadow(pose)}<g transform="${tiltOf(pose)}">${ingot(id)}${engFace(id, pose, true)}</g>${hands(id, pose)}${extra(pose)}`;
}
function visor(id, pose) {
  const E = GOLD.a;
  const eyes = {
    point: `<rect x="94" y="135" width="13" height="18" rx="6.5" fill="${E}"/><rect x="133" y="135" width="13" height="18" rx="6.5" fill="${E}"/>`,
    wow: `<circle cx="101" cy="144" r="9" fill="none" stroke="${E}" stroke-width="4"/><circle cx="139" cy="144" r="9" fill="none" stroke="${E}" stroke-width="4"/>`,
    think: `<path d="M92 142h17v3a8.5 8.5 0 0 1-17 0z" fill="${E}"/><path d="M131 142h17v3a8.5 8.5 0 0 1-17 0z" fill="${E}"/>`,
    happy: `<path d="M92 148q9-12 18 0M130 148q9-12 18 0" stroke="${E}" stroke-width="4.5" stroke-linecap="round" fill="none"/>`,
    worry: `<rect x="94" y="137" width="12" height="16" rx="6" fill="${E}" transform="rotate(12 100 145)"/><rect x="134" y="137" width="12" height="16" rx="6" fill="${E}" transform="rotate(-12 140 145)"/>`,
  }[pose];
  return `${shadow(pose)}<g transform="${tiltOf(pose)}">${ingot(id)}
    <path d="M80 126L160 126L164 166L76 166Z" fill="url(#${id}glass)" stroke="${GOLD.e}" stroke-width="2"/>
    <path d="M84 130L150 130" stroke="#fff" stroke-opacity=".07" stroke-width="4" stroke-linecap="round"/>
    <g filter="url(#${id}glow)">${eyes}</g>
    <path d="M86 160h68" stroke="${GOLD.b}" stroke-opacity=".18" stroke-width="1"/></g>${hands(id, pose)}${extra(pose)}`;
}
function minted(id, pose) {
  // Узлы знака TRAI: два верхних — глаза, линии сети — «брови и нос»
  const look = { point: [3, 0], wow: [0, 0], think: [-3, -3], happy: [0, 0], worry: [0, 2] }[pose];
  const eye = (cx) => {
    if (pose === 'happy') return `<circle cx="${cx}" cy="120" r="14" fill="url(#${id}node)"/><path d="M${cx - 7} 123q7-9 14 0" stroke="${ENG}" stroke-width="3.4" stroke-linecap="round" fill="none"/>`;
    const r = pose === 'wow' ? 16 : 14, pr = pose === 'wow' ? 5.5 : 4.6;
    const lid = pose === 'think' ? `<path d="M${cx - r} 120a${r} ${r} 0 0 1 ${r * 2} 0z" fill="${GOLD.d}"/><path d="M${cx - r + 1} 120h${r * 2 - 2}" stroke="${ENG}" stroke-width="2"/>` : '';
    return `<circle cx="${cx}" cy="120" r="${r}" fill="url(#${id}node)"/><circle cx="${cx}" cy="120" r="${r - 1}" fill="none" stroke="#FFF3D3" stroke-opacity=".45" stroke-width="1.2"/><circle cx="${cx + look[0]}" cy="${123 + look[1]}" r="${pr}" fill="${ENG}"/><circle cx="${cx + look[0] - 1.6}" cy="${121.4 + look[1]}" r="1.4" fill="#FFF3D0"/>${lid}`;
  };
  const browY = { wow: 98, worry: 104 }[pose];
  const brows = pose === 'worry' ? `<path d="M80 106L100 100M160 106L140 100" stroke="${ENG}" stroke-width="3" stroke-linecap="round" opacity=".8"/>` : pose === 'wow' ? `<path d="M80 ${browY}L100 ${browY - 3}M140 ${browY - 3}L160 ${browY}" stroke="${ENG}" stroke-width="3" stroke-linecap="round" opacity=".8"/>` : '';
  const mouth = { point: 'M112 196q8 5 16 0', wow: '', think: 'M113 197h14', happy: 'M108 192q12 12 24 0', worry: 'M110 199q5-5 10 0t10 0' }[pose];
  return `${shadow(pose, 58)}<g transform="${tiltOf(pose)}">
    <rect x="70" y="40" width="100" height="206" rx="16" fill="url(#${id}mint)"/>
    <rect x="70" y="40" width="100" height="206" rx="16" fill="none" stroke="#FFF8E6" stroke-opacity=".6" stroke-width="1.4"/>
    <rect x="79" y="49" width="82" height="188" rx="10" fill="none" stroke="${GOLD.d}" stroke-width="1.4" opacity=".7"/>
    <text x="120" y="66" text-anchor="middle" font-family="Inter, sans-serif" font-weight="700" font-size="11" letter-spacing="4" fill="${GOLD.e}">TRAI</text>
    <ellipse cx="120" cy="150" rx="36" ry="64" fill="url(#${id}field)" opacity=".92"/>
    <ellipse cx="120" cy="150" rx="36" ry="64" fill="none" stroke="${GOLD.hi}" stroke-opacity=".35" stroke-width="1.2"/>
    <path d="M101 120H139M120 120V176M101 120L120 150M139 120L120 150" stroke="${GOLD.b}" stroke-width="3.4" stroke-linecap="round" opacity=".9"/>
    ${eye(101)}${eye(139)}
    <circle cx="120" cy="150" r="5" fill="url(#${id}node)"/><circle cx="120" cy="178" r="9" fill="url(#${id}node)"/>
    ${brows}${mouth ? `<path d="${mouth}" stroke="${ENG}" stroke-width="3.2" stroke-linecap="round" fill="none" opacity=".9"/>` : pose === 'wow' ? `<ellipse cx="120" cy="198" rx="4.5" ry="5.5" fill="${ENG}"/>` : ''}
    <text x="120" y="224" text-anchor="middle" font-family="Inter, sans-serif" font-weight="600" font-size="7.5" letter-spacing="1.8" fill="${GOLD.e}" opacity=".8">FINE GOLD 999.9</text>
    <path d="M78 52L78 232" stroke="#fff" stroke-opacity=".25" stroke-width="4" stroke-linecap="round"/>
  </g>${extra(pose)}`;
}

export const BAR_POSES = ['point', 'wow', 'think', 'happy', 'worry'];
export const BAR_VARIANTS = { cast: cast, hands: withHands, visor, minted };
let seq = 0;
export function barMascot(variant, pose, o = {}) {
  const id = o.id || `b${++seq}`, fn = BAR_VARIANTS[variant] || cast;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280" width="${o.w || 240}" height="${o.h || 280}">${defs(id)}${fn(id, BAR_POSES.includes(pose) ? pose : 'point')}</svg>`;
}
