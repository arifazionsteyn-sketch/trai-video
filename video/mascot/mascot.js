// Талисман TRAI для роликов — три направления на выбор владельцу (эскизы, 10.12.2026):
//   agent — «Агент»: маленький робот-аналитик, антенны и ладони — золотые узлы из знака TRAI;
//   owl   — «Сова-аналитик»: тёмная сова, глаза-узлы в золотых кольцах, кисточки ушей с узлами;
//   bar   — «Слиток»: золотой слиток с лицом и тонкими графитовыми руками.
// Всё — векторный SVG в цветах «Обсидиан» (чёрный, графит, золото), без неона. Позы: point, wow, think, happy, worry.
// mascot(kind, pose, { id }) → строка <svg>; одинаковый каждый день, анимируется в кадре роликов (scene*.html) без ИИ и бесплатно.

const G = { hi: '#FBEBC0', mid: '#E9C982', lo: '#C9A05A', deep: '#94703A', rod: '#B8914C' };
const INK = { a: '#2B3038', b: '#15181D', c: '#0B0D10', line: '#3A4049', soft: '#8B929D' };

function defs(id) {
  return `<defs>
  <radialGradient id="${id}gb" cx=".36" cy=".3" r=".78"><stop offset="0" stop-color="${G.hi}"/><stop offset=".55" stop-color="${G.mid}"/><stop offset="1" stop-color="${G.lo}"/></radialGradient>
  <linearGradient id="${id}gk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${INK.a}"/><stop offset="1" stop-color="${INK.b}"/></linearGradient>
  <linearGradient id="${id}gs" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#101318"/><stop offset="1" stop-color="#050608"/></linearGradient>
  <linearGradient id="${id}gbar" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${G.hi}"/><stop offset=".45" stop-color="${G.mid}"/><stop offset="1" stop-color="${G.deep}"/></linearGradient>
  <linearGradient id="${id}gtop" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FFF3D3"/><stop offset="1" stop-color="${G.mid}"/></linearGradient>
  <filter id="${id}glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
</defs>`;
}
const node = (id, x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="url(#${id}gb)"/><circle cx="${x}" cy="${y}" r="${r - .8}" fill="none" stroke="#FFF3D3" stroke-opacity=".35" stroke-width="1.2"/>`;
// маленький знак TRAI (сеть из узлов) — эмблема на груди
const emblem = (id, x, y, s) => `<g transform="translate(${x} ${y}) scale(${s})"><path d="M-22 -20H22M0 -20V20M-22 -20L0 2M22 -20L0 2" stroke="${G.rod}" stroke-width="3.2" stroke-linecap="round" fill="none"/>${node(id, -22, -20, 6)}${node(id, 22, -20, 6)}${node(id, 0, 2, 4)}${node(id, 0, 20, 8)}</g>`;
const shadow = (y = 262, rx = 54) => `<ellipse cx="120" cy="${y}" rx="${rx}" ry="7" fill="#000" opacity=".45"/>`;
// мысли «…», искры удивления, капля волнения
const dots = (x, y) => `<g fill="${G.mid}" opacity=".9"><circle cx="${x}" cy="${y}" r="3.2"/><circle cx="${x + 12}" cy="${y - 6}" r="4.2"/><circle cx="${x + 27}" cy="${y - 14}" r="5.4"/></g>`;
const spark = (x, y, s = 1) => `<g transform="translate(${x} ${y}) scale(${s})" stroke="${G.mid}" stroke-width="3" stroke-linecap="round"><path d="M0 -14V-6M0 6V14M-14 0H-6M6 0H14"/></g>`;
const drop = (x, y) => `<path d="M${x} ${y - 9}C${x + 6} ${y - 1} ${x + 7} ${y + 3} ${x} ${y + 7}C${x - 7} ${y + 3} ${x - 6} ${y - 1} ${x} ${y - 9}Z" fill="#7DA3C7" opacity=".85"/>`;
const arm = (d, w = 9) => `<path d="${d}" stroke="${INK.line}" stroke-width="${w + 3}" stroke-linecap="round" fill="none"/><path d="${d}" stroke="${INK.a}" stroke-width="${w}" stroke-linecap="round" fill="none"/>`;

// ---------- «Агент» ----------
function agent(id, pose) {
  const eyeC = G.mid;
  const eyes = {
    point: `<rect x="96" y="86" width="16" height="23" rx="8" fill="${eyeC}"/><rect x="132" y="86" width="16" height="23" rx="8" fill="${eyeC}"/>`,
    wow: `<circle cx="102" cy="96" r="11" fill="none" stroke="${eyeC}" stroke-width="5"/><circle cx="138" cy="96" r="11" fill="none" stroke="${eyeC}" stroke-width="5"/>`,
    think: `<path d="M90 96h18v4a9 9 0 0 1-18 0z" fill="${eyeC}"/><path d="M128 96h18v4a9 9 0 0 1-18 0z" fill="${eyeC}"/>`,
    happy: `<path d="M90 101q9-13 18 0M130 101q9-13 18 0" stroke="${eyeC}" stroke-width="5.5" stroke-linecap="round" fill="none"/>`,
    worry: `<rect x="92" y="91" width="15" height="18" rx="7" fill="${eyeC}" transform="rotate(12 99 100)"/><rect x="133" y="91" width="15" height="18" rx="7" fill="${eyeC}" transform="rotate(-12 140 100)"/><path d="M90 85l16-6M150 85l-16-6" stroke="${eyeC}" stroke-width="3.5" stroke-linecap="round"/>`,
  }[pose];
  const mouth = {
    point: `<path d="M112 116q8 5 16 0" stroke="${eyeC}" stroke-width="3.5" stroke-linecap="round" fill="none" opacity=".85"/>`,
    wow: `<ellipse cx="120" cy="118" rx="5" ry="6" fill="none" stroke="${eyeC}" stroke-width="3.5" opacity=".9"/>`,
    think: `<path d="M113 118h12" stroke="${eyeC}" stroke-width="3.5" stroke-linecap="round" opacity=".8"/>`,
    happy: `<path d="M106 112q14 14 28 0" stroke="${eyeC}" stroke-width="4" stroke-linecap="round" fill="none"/>`,
    worry: `<path d="M110 120q5-5 10 0t10 0" stroke="${eyeC}" stroke-width="3.5" stroke-linecap="round" fill="none" opacity=".85"/>`,
  }[pose];
  // руки: от плеч (86,168) и (154,168); ладони — золотые узлы
  const arms = {
    point: { l: 'M86 170Q70 190 74 212', lh: [74, 214], r: 'M154 168Q182 150 204 128', rh: [207, 125] },
    wow: { l: 'M86 168Q60 160 52 138', lh: [51, 134], r: 'M154 168Q180 160 188 138', rh: [189, 134] },
    think: { l: 'M86 172Q72 196 80 214', lh: [81, 216], r: 'M154 170Q150 150 134 146', rh: [130, 146] },
    happy: { l: 'M86 166Q62 140 66 112', lh: [66, 108], r: 'M154 166Q178 140 174 112', rh: [174, 108] },
    worry: { l: 'M86 172Q96 196 108 200', lh: [111, 201], r: 'M154 172Q144 196 132 200', rh: [129, 201] },
  }[pose];
  const handsFront = pose === 'think' || pose === 'worry';
  const handsSvg = node(id, arms.lh[0], arms.lh[1], 8.5) + node(id, arms.rh[0], arms.rh[1], 8.5);
  const extra = { point: '', wow: spark(64, 30, .9) + spark(178, 30, .9), think: dots(170, 54), happy: '', worry: drop(176, 74) }[pose];
  const tilt = { point: 4, wow: 0, think: -6, happy: 0, worry: 0 }[pose];
  return `${shadow()}
  <g>${arm(arms.l)}${handsFront ? '' : arm(arms.r)}</g>
  <rect x="98" y="214" width="15" height="34" rx="7" fill="${INK.b}" stroke="${INK.line}" stroke-width="1.5"/><rect x="127" y="214" width="15" height="34" rx="7" fill="${INK.b}" stroke="${INK.line}" stroke-width="1.5"/>
  <ellipse cx="104" cy="250" rx="13" ry="6" fill="${G.deep}"/><ellipse cx="136" cy="250" rx="13" ry="6" fill="${G.deep}"/>
  <rect x="80" y="150" width="80" height="76" rx="28" fill="url(#${id}gk)" stroke="${INK.line}" stroke-width="1.5"/>
  ${emblem(id, 120, 186, .62)}
  <rect x="111" y="140" width="18" height="14" rx="5" fill="${INK.b}"/>
  <g transform="rotate(${tilt} 120 98)">
    <path d="M98 52L84 24M142 52L156 24" stroke="${G.rod}" stroke-width="3.4" stroke-linecap="round"/>
    ${node(id, 83, 22, 9.5)}${node(id, 157, 22, 9.5)}
    <rect x="56" y="48" width="128" height="98" rx="36" fill="url(#${id}gk)" stroke="${G.deep}" stroke-width="2"/>
    <rect x="70" y="62" width="100" height="70" rx="25" fill="url(#${id}gs)"/>
    <path d="M80 70q40-10 80 0" stroke="#fff" stroke-opacity=".05" stroke-width="6" stroke-linecap="round" fill="none"/>
    <g filter="url(#${id}glow)">${eyes}${mouth}</g>
    ${node(id, 120, 49, 5)}
  </g>
  ${handsFront ? arm(arms.r) : ''}${handsSvg}${extra}`;
}

// ---------- «Сова-аналитик» ----------
function owl(id, pose) {
  const look = { point: [5, 0], wow: [0, 0], think: [-5, -6], happy: [0, 0], worry: [0, 3] }[pose];
  const eye = (cx) => {
    const ring = `<circle cx="${cx}" cy="104" r="25" fill="${INK.c}"/><circle cx="${cx}" cy="104" r="23" fill="none" stroke="url(#${id}gb)" stroke-width="5"/>`;
    if (pose === 'happy') return ring + `<path d="M${cx - 11} 108q11-14 22 0" stroke="${G.mid}" stroke-width="5" stroke-linecap="round" fill="none" filter="url(#${id}glow)"/>`;
    const r = pose === 'wow' ? 11 : 8.5;
    const lid = pose === 'think' ? `<path d="M${cx - 21} 96a21 21 0 0 1 42 0z" fill="${INK.a}"/>` : pose === 'worry' ? `<path d="M${cx - 22} ${cx < 120 ? 96 : 86}L${cx + 22} ${cx < 120 ? 86 : 96}L${cx + 22} 78L${cx - 22} 78z" fill="${INK.a}"/>` : '';
    return ring + `<circle cx="${cx + look[0]}" cy="${104 + look[1]}" r="${r}" fill="url(#${id}gb)" filter="url(#${id}glow)"/><circle cx="${cx + look[0] - 3}" cy="${101 + look[1]}" r="2.4" fill="#FFF8E6"/>` + lid;
  };
  const wingR = { point: 'M168 150Q206 128 214 104Q200 132 176 176Z', wow: 'M170 146Q206 116 206 92Q196 130 176 172Z', think: 'M170 152Q160 150 140 150Q156 168 176 178Z', happy: 'M170 146Q210 120 210 88Q198 128 176 172Z', worry: 'M168 156Q176 196 150 206Q170 190 166 170Z' }[pose];
  const wingL = { point: 'M72 152Q58 186 70 212Q62 184 66 160Z', wow: 'M70 146Q34 116 34 92Q44 130 64 172Z', think: 'M72 152Q58 186 70 212Q62 184 66 160Z', happy: 'M70 146Q30 120 30 88Q42 128 64 172Z', worry: 'M72 156Q64 196 90 206Q70 190 74 170Z' }[pose];
  const extra = { point: '', wow: spark(56, 50, .85) + spark(184, 46, .85), think: dots(172, 56), happy: '', worry: drop(178, 70) }[pose];
  const beak = pose === 'wow' ? `<path d="M120 126l-8 9h16z" fill="${G.lo}"/><ellipse cx="120" cy="140" rx="5" ry="4" fill="${INK.c}"/>` : `<path d="M111 126h18l-9 14z" fill="url(#${id}gb)"/>`;
  // перья на груди — тихие «свечи» графика
  const candles = [[100, 176, 14, 1], [112, 170, 22, 0], [124, 180, 12, 1], [136, 168, 26, 1]].map(([x, y, h, up]) => `<rect x="${x}" y="${y}" width="6" height="${h}" rx="2" fill="${up ? '#2E9873' : '#B04D55'}" opacity=".55"/><path d="M${x + 3} ${y - 5}v${h + 10}" stroke="${up ? '#2E9873' : '#B04D55'}" stroke-width="1.5" opacity=".55"/>`).join('');
  return `${shadow(256, 50)}
  <path d="${wingL}" fill="${INK.a}" stroke="${INK.line}" stroke-width="1.5"/>
  <path d="M120 40C70 40 62 84 64 130C66 196 84 244 120 246C156 244 174 196 176 130C178 84 170 40 120 40Z" fill="url(#${id}gk)" stroke="${INK.line}" stroke-width="1.5"/>
  <path d="M120 150C96 150 88 176 90 204C92 230 104 240 120 240C136 240 148 230 150 204C152 176 144 150 120 150Z" fill="#1E2228"/>
  ${candles}
  <path d="M82 60L70 30L98 50M158 60L170 30L142 50" fill="${INK.a}" stroke="${INK.line}" stroke-width="1.5" stroke-linejoin="round"/>
  ${node(id, 70, 28, 7.5)}${node(id, 170, 28, 7.5)}
  <path d="M84 74Q120 60 156 74" stroke="${G.rod}" stroke-width="3" stroke-linecap="round" fill="none" opacity=".8"/>
  ${eye(95)}${eye(145)}${beak}
  <path d="${wingR}" fill="${INK.a}" stroke="${INK.line}" stroke-width="1.5"/>
  <path d="M106 244l-6 10M114 246v11M134 244l6 10M126 246v11" stroke="${G.lo}" stroke-width="4" stroke-linecap="round"/>
  ${extra}`;
}

// ---------- «Слиток» ----------
function bar(id, pose) {
  const eyes = {
    point: `<ellipse cx="102" cy="150" rx="7" ry="10" fill="#2A1E0C"/><ellipse cx="138" cy="150" rx="7" ry="10" fill="#2A1E0C"/><circle cx="104" cy="146" r="2.4" fill="#FFF3D3"/><circle cx="140" cy="146" r="2.4" fill="#FFF3D3"/>`,
    wow: `<circle cx="102" cy="150" r="11" fill="#2A1E0C"/><circle cx="138" cy="150" r="11" fill="#2A1E0C"/><circle cx="105" cy="146" r="3.4" fill="#FFF3D3"/><circle cx="141" cy="146" r="3.4" fill="#FFF3D3"/>`,
    think: `<path d="M94 150h16v2a8 8 0 0 1-16 0z" fill="#2A1E0C"/><path d="M130 150h16v2a8 8 0 0 1-16 0z" fill="#2A1E0C"/>`,
    happy: `<path d="M94 154q8-12 16 0M130 154q8-12 16 0" stroke="#2A1E0C" stroke-width="5" stroke-linecap="round" fill="none"/>`,
    worry: `<ellipse cx="102" cy="152" rx="6.5" ry="9" fill="#2A1E0C"/><ellipse cx="138" cy="152" rx="6.5" ry="9" fill="#2A1E0C"/><path d="M92 140l15-6M148 140l-15-6" stroke="#2A1E0C" stroke-width="3.5" stroke-linecap="round"/>`,
  }[pose];
  const mouth = { point: 'M112 170q8 6 16 0', wow: '', think: 'M114 172h12', happy: 'M106 166q14 16 28 0', worry: 'M110 174q5-5 10 0t10 0' }[pose];
  const mouthSvg = pose === 'wow' ? `<ellipse cx="120" cy="172" rx="6" ry="7" fill="#2A1E0C"/>` : `<path d="${mouth}" stroke="#2A1E0C" stroke-width="4" stroke-linecap="round" fill="none"/>`;
  const arms = {
    point: { l: 'M62 176Q46 196 50 214', lh: [50, 217], r: 'M178 170Q198 150 212 128', rh: [214, 125] },
    wow: { l: 'M62 168Q40 150 38 126', lh: [38, 122], r: 'M178 168Q200 150 202 126', rh: [202, 122] },
    think: { l: 'M62 178Q46 198 52 216', lh: [52, 219], r: 'M178 176Q174 196 150 190', rh: [146, 189] },
    happy: { l: 'M62 166Q40 140 44 110', lh: [44, 106], r: 'M178 166Q200 140 196 110', rh: [196, 106] },
    worry: { l: 'M62 178Q70 204 88 210', lh: [91, 211], r: 'M178 178Q170 204 152 210', rh: [149, 211] },
  }[pose];
  const extra = { point: '', wow: spark(60, 78, .85) + spark(182, 74, .85), think: dots(168, 94), happy: spark(52, 84, .6) + spark(190, 84, .6), worry: drop(184, 112) }[pose];
  const front = pose === 'think' || pose === 'worry';
  const glove = (x, y) => `<circle cx="${x}" cy="${y}" r="8" fill="${INK.a}" stroke="${G.deep}" stroke-width="2"/>`;
  return `${shadow(256, 64)}
  ${arm(arms.l, 7)}${front ? '' : arm(arms.r, 7)}
  <path d="M100 222v26M140 222v26" stroke="${INK.a}" stroke-width="9" stroke-linecap="round"/><ellipse cx="96" cy="250" rx="12" ry="5.5" fill="${INK.b}"/><ellipse cx="144" cy="250" rx="12" ry="5.5" fill="${INK.b}"/>
  <path d="M74 96L166 96L184 226L56 226Z" fill="url(#${id}gbar)"/>
  <path d="M74 96L166 96L176 84L84 84Z" fill="url(#${id}gtop)"/>
  <path d="M166 96L184 226L190 214L176 84Z" fill="${G.deep}"/>
  <path d="M74 96L166 96" stroke="#FFF3D3" stroke-opacity=".6" stroke-width="1.5"/>
  <path d="M82 104L72 214" stroke="#FFF8E6" stroke-opacity=".35" stroke-width="5" stroke-linecap="round"/>
  <text x="120" y="121" text-anchor="middle" font-family="Inter, sans-serif" font-weight="700" font-size="12" letter-spacing="4" fill="#7A5A26" opacity=".8">TRAI</text><text x="120" y="207" text-anchor="middle" font-family="Inter, sans-serif" font-weight="600" font-size="10" letter-spacing="2" fill="#7A5A26" opacity=".6">999.9</text>
  ${eyes}${mouthSvg}
  ${front ? arm(arms.r, 7) : ''}${glove(arms.lh[0], arms.lh[1])}${glove(arms.rh[0], arms.rh[1])}${extra}`;
}

export const POSES = ['point', 'wow', 'think', 'happy', 'worry'];
export const POSE_RU = { point: 'показывает', wow: 'удивлён', think: 'думает', happy: 'радуется', worry: 'тревожится' };
export const KINDS = { agent: '«Агент» — робот-аналитик', owl: '«Сова-аналитик»', bar: '«Слиток»' };
let seq = 0;
export function mascot(kind, pose, o = {}) {
  const id = o.id || `m${++seq}`;
  const body = (kind === 'owl' ? owl : kind === 'bar' ? bar : agent)(id, POSES.includes(pose) ? pose : 'point');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 280" width="${o.w || 240}" height="${o.h || 280}">${defs(id)}${body}</svg>`;
}
