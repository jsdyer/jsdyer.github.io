// Each model takes the units printed next to its controls.
export const fridges = [
  ['ARCTIS-30IW', 551, 454, 3458],
  ['ARCTIS-30', 467, 454, 3457],
  ['ARCTIS-24SR', 350, 244, 3726],
  ['ARCTIS-24I', 464, 237, 4963],
];
export const listing = (id) =>
  'https://spl-lpi.nrcan-rncan.gc.ca/en-US/details/?id=' +
  id +
  '&product=refr_refr-freezers';
export function energy({ one, two, rate, years, premium }) {
  const annual = ((fridges[one][1] - fridges[two][1]) * rate) / 100;
  return {
    annual,
    net: annual * years - premium,
    payback: annual > 0 ? premium / annual : null,
  };
}
export function trip({ km, mb, bytes, extra }) {
  const wire = km / 200,
    send = (8 * bytes) / (mb * 1000);
  const stages = [send, wire, extra, send, wire];
  return { wire, send, stages, total: 2 * (wire + send) + extra };
}
export function packet(stages, t) {
  let i = 0;
  while (i < 4 && t >= stages[i]) t -= stages[i++];
  const f = Math.max(0, Math.min(1, t / stages[i]));
  return { i, position: [0, f, 1, 1, 1 - f][i] };
}
export function flow({ wide, deep, speed }) {
  const strips = [
    [5, 0.5, 0.4],
    [wide, deep, speed],
    [5, 0.5, 0.4],
  ].map(([w, d, v]) => ({ w, d, v, q: w * d * v }));
  return {
    strips,
    total: strips.reduce((s, a) => s + a.q, 0),
    area: wide * deep + 5,
  };
}
export function sale({ cost, price, goal }) {
  // Whole cents and integer percentage targets keep exact cents from rounding up twice.
  const c = Math.round(cost * 100),
    p = Math.round(price * 100),
    g = p - c;
  return {
    profit: g / 100,
    margin: g / p,
    markup: g / c,
    target: Math.ceil((c * 100) / (100 - goal)) / 100,
  };
}
