import { fridges, packet } from './model.mjs';
const teal = '#70e1c9',
  gold = '#ffcc68',
  red = '#ff856f',
  ink = '#11263a',
  white = '#fff8dc',
  blue = '#8ac5ff';
const many = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
const rect = (x, y, w, h, c, r = 0) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`;
const dot = (x, y, r, c) =>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
const path = (d, c, s = 'none', w = 1) =>
  `<path d="${d}" fill="${c}" stroke="${s}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
const t = (x, y, s, cls = '') =>
  `<text x="${x}" y="${y}" class="${cls}" text-anchor="middle">${s}</text>`;
const group = (x, y, body, scale = 1) =>
  `<g transform="translate(${x} ${y}) scale(${scale})">${body}</g>`;
const fmt = (n) => n.toLocaleString('en-CA', { maximumFractionDigits: 2 });
export function fridge({ one, two, rate }) {
  return [one, two]
    .map((j, i) => {
      const [name, k, l] = fridges[j],
        c = i ? teal : gold,
        r = Math.sqrt(l / 454);
      const cabinet =
        rect(-88, -256, 176, 256, c, 12) +
        rect(-78, -245, 156, 234, ink, 6) +
        rect(-69, -234, 138, 212, '#d3edf2', 4) +
        path('M88 -245L122 -222V-24L88 -10Z', c) +
        path('M96 -223L115 -210V-41L96 -32Z', '#588291') +
        many(3, (i) => rect(93, -82 - i * 52, 26, 11, white, 2)) +
        many(3, (i) => rect(-66, -178 + i * 50, 132, 5, '#5a8593')) +
        many(
          3,
          (i) =>
            rect(-55 + i * 35, -208, 29, 30, [blue, white, blue][i], 5) +
            rect(-52 + i * 35, -202, 23, 4, '#678da9'),
        ) +
        many(
          2,
          (i) =>
            rect(-54 + i * 25, -159, 18, 31, white, 3) +
            rect(-50 + i * 25, -168, 10, 12, red, 2) +
            rect(-54 + i * 25, -150, 18, 11, blue),
        ) +
        rect(9, -153, 42, 25, red, 7) +
        rect(5, -156, 50, 6, ink, 2) +
        many(
          5,
          (i) =>
            dot(-48 + 24 * i, -90, 12, [red, gold, '#72b94c', red, gold][i]) +
            path('M' + (-48 + 24 * i) + ' -102l4 -5', 'none', '#12653f', 3),
        ) +
        rect(-60, -66, 120, 38, '#98c7d1', 6) +
        rect(-18, -61, 36, 5, ink, 2);
      return group(
        i ? 423 : 138,
        0,
        t(0, 27, (i ? 'B' : 'A') + ' · ' + name) +
          t(0, 55, l + ' L', 'tag') +
          group(0, 331, cabinet, r) +
          rect(-119, 347, 238, 77, c, 8) +
          t(0, 379, k + ' kWh/yr', 'dark big') +
          t(0, 407, '$' + ((k * rate) / 100).toFixed(2) + ' / year', 'dark'),
      );
    })
    .join('');
}
const cable = 'M74 130 C154 48 172 78 204 202 S303 331 335 202 S410 52 486 130';
function terminal(x, name, c) {
  return group(
    x,
    0,
    rect(-48, 85, 96, 90, c, 10) +
      rect(-40, 94, 80, 64, ink, 4) +
      many(
        3,
        (i) =>
          rect(-28, 105 + 16 * i, 56, 10, '#54738b', 2) +
          dot(-19, 110 + 16 * i, 3, c),
      ) +
      t(0, 58, name) +
      t(0, 201, x < 100 ? 'Send' : 'Reply', 'tag'),
  );
}
export function fibre({ km }, m) {
  return (
    path(cable, 'none', '#061324', 36) +
    path(cable, 'none', '#456780', 25) +
    `<path id="cable" d="${cable}" fill="none" stroke="${teal}" stroke-width="4" stroke-dasharray="8 6"/>` +
    terminal(57, 'Home', teal) +
    terminal(503, 'Host', gold) +
    t(280, 40, fmt(km) + ' km', 'big') +
    t(280, 66, 'ONE WAY', 'tag') +
    '<g id="pulse">' +
    dot(0, 0, 24, '#ffd77955') +
    dot(0, 0, 13, gold) +
    dot(0, 0, 6, white) +
    '</g>' +
    [0, 1, 2, 3, 4]
      .map((i) =>
        group(
          56 + 112 * i,
          349,
          rect(-53, -23, 106, 54, '#27475d', 8) +
            t(0, 6, ['Send', 'Travel', 'Wait', 'Reply', 'Return'][i], 'tag'),
        ),
      )
      .join('') +
    rect(4, 399, 552, 2, '#557287') +
    t(280, 433, fmt(m.total) + ' ms round trip', 'big')
  );
}
export function replay(svg, m, f) {
  const { i, position } = packet(m.stages, m.total * f),
    p = svg.querySelector('#cable'),
    a = p.getPointAtLength(position * p.getTotalLength());
  svg
    .querySelector('#pulse')
    .setAttribute('transform', 'translate(' + a.x + ' ' + a.y + ')');
  for (const [j, r] of [...svg.querySelectorAll('g>rect[y="-23"]')].entries()) {
    r.setAttribute('stroke', j === i ? gold : 'none');
    r.setAttribute('stroke-width', 4);
  }
  return f >= 1
    ? 'Reply received'
    : [
        'Putting the request on the link',
        'Request travelling',
        'Other delay, gathered at the host',
        'Putting the reply on the link',
        'Reply travelling',
      ][i];
}
// Across the river, the area of each rectangle follows its width and depth.
// The separate top view shows one second of travel at each strip’s mean speed.
export function river({ wide, deep }, m) {
  const k = 464 / (10 + wide),
    h = 155 / Math.max(3, deep),
    left = 48 + 5 * k,
    right = 512 - 5 * k;
  let bed =
    'M0 70L48 111v' +
    0.5 * h +
    'H' +
    left +
    'v' +
    (deep - 0.5) * h +
    'H' +
    right +
    'V' +
    (111 + 0.5 * h) +
    'H512V111L560 70V300H0Z';
  return (
    rect(0, 0, 560, 300, '#abdce7', 14) +
    dot(453, 48, 28, gold) +
    path(
      'M0 58L74 21 147 68 239 32 298 65 385 36 477 78 560 29V113H0Z',
      '#5d8e95',
    ) +
    many(28, (i) =>
      path(
        'M' +
          20 * i +
          ' 103l12 -' +
          (28 + (i % 4) * 7) +
          ' 15 ' +
          (28 + (i % 4) * 7) +
          'Z',
        '#225856',
      ),
    ) +
    rect(48, 111, 464, 189, '#2188aa') +
    path(bed, '#936444') +
    '<defs><clipPath id="earth">' +
    path(bed, 'white') +
    '</clipPath></defs><g clip-path="url(#earth)">' +
    many(5, (i) =>
      path(
        'M0 ' + (110 + 42 * i) + 'q75 -12 110 0t110 0t110 0t110 0t120 0',
        'none',
        '#b38360',
        2,
      ),
    ) +
    '</g>' +
    rect(left, 111, right - left, deep * h, '#075981') +
    rect(48, 103, 464, 8, '#abdce7') +
    path('M48 111H512', 'none', white, 3) +
    many(16, (i) =>
      path('M' + (54 + 29 * i) + ' 115q6 4 13 0', 'none', teal, 2),
    ) +
    rect(185, 52, 190, 34, ink, 6) +
    t(280, 76, 10 + wide + ' m across') +
    path('M48 98V88H512V98', 'none', ink, 2) +
    path(
      'M' +
        left +
        ' 121V' +
        (111 + deep * h) +
        'M' +
        right +
        ' 121V' +
        (111 + deep * h),
      'none',
      white,
      2,
    ) +
    path('M280 111v' + deep * h + 'm-8 0h16', 'none', gold, 3) +
    rect(217, Math.min(263, 118 + deep * h), 126, 32, ink, 4) +
    t(280, Math.min(263, 118 + deep * h) + 22, fmt(deep) + ' m deep') +
    t(280, 327, 'FROM ABOVE  /  ONE SECOND OF FLOW', 'tag') +
    m.strips
      .map(({ v, w }, i) => {
        const x = [48, left, right][i],
          width = k * w,
          dx = x + width / 2;
        return (
          rect(x, 343, width - 1, 106, i === 1 ? '#075981' : '#2188aa') +
          many(Math.max(1, Math.floor(width / 53)), (j) => {
            const a =
                x + ((j + 0.5) * width) / Math.max(1, Math.floor(width / 53)),
              d = v * 21;
            return (
              dot(a, 356, 4, white) +
              (v
                ? path(
                    'M' + a + ' 356v' + d + (d >= 7 ? 'm-5 -6l5 6 5 -6' : ''),
                    'none',
                    gold,
                    3,
                  )
                : '')
            );
          }) +
          t(dx, 438, fmt(v) + ' m/s', 'tag') +
          t(dx, 473, w + ' m')
        );
      })
      .join('')
  );
}
function arc(x, y, r, part, c, w) {
  if (part <= 0) return '';
  const a = 2 * Math.PI * part;
  return part >= 1
    ? `<circle cx="${x}" cy="${y}" r="${r}" stroke="${c}" stroke-width="${w}" fill="none"/>`
    : path(
        'M' +
          x +
          ' ' +
          (y - r) +
          ' A' +
          r +
          ' ' +
          r +
          ' 0 ' +
          (part > 0.5 ? 1 : 0) +
          ' 1 ' +
          (x + r * Math.sin(a)) +
          ' ' +
          (y - r * Math.cos(a)),
        'none',
        c,
        w,
      ).replace('round', 'butt');
}
export function till({ cost, price }, m) {
  const c = m.profit < 0 ? red : teal;
  return (
    rect(53, 19, 454, 135, white, 6) +
    many(23, (i) =>
      path('M' + (53 + i * 19.72) + ' 152l10 10 10 -10Z', white),
    ) +
    t(280, 47, 'ONE SALE   /   CAD', 'dark tag') +
    t(280, 81, '$' + fmt(price) + '  −  $' + fmt(cost), 'dark big') +
    t(280, 109, 'Price                 Cost', 'dark tag') +
    t(
      280,
      139,
      (m.profit < 0 ? 'Gross loss' : 'Gross profit') +
        '   $' +
        fmt(Math.abs(m.profit)),
      'dark',
    ) +
    [
      [m.margin, price, 'Margin', 'selling price'],
      [m.markup, cost, 'Markup', 'cost'],
    ]
      .map(([v, b, name, base], i) => {
        const x = 140 + 280 * i,
          p = Math.abs(v),
          whole = Math.floor(p + 1e-10);
        return (
          t(x, 211, name, 'big') +
          arc(x, 320, 83, 1, '#43627b', 20) +
          arc(x, 320, 83, Math.max(0, p - whole), c, 20) +
          (whole ? arc(x, 320, 101, 1, c, 4) : '') +
          t(x, 317, fmt(100 * v) + '%', Math.abs(v) < 10 ? 'big' : '') +
          t(
            x,
            346,
            whole
              ? fmt(whole) + (whole === 1 ? ' full turn' : ' turns')
              : 'of ' + (i ? 'cost' : 'price'),
            'tag',
          ) +
          t(x, 461, '$' + fmt(b) + ' = one turn')
        );
      })
      .join('')
  );
}
