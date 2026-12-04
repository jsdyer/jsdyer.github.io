// A reply label and a covering route are independent pieces of evidence.
function ipv4(ip) {
  const parts = String(ip).split('.');
  if (parts.length !== 4 || parts.some(p => !/^\d{1,3}$/.test(p) || +p > 255)) return null;
  return parts.reduce((v,p) => v * 256 + Number(p), 0);
}

export function covering(ip, routes) {
  const value = ipv4(ip);
  if (value === null) return null;
  let best = -1, match = null;
  for (const [prefix] of routes) {
    const [base,bits] = prefix.split('/');
    const n = ipv4(base), width = Number(bits);
    if (n === null || !Number.isInteger(width) || width > 32 || width <= best) continue;
    const size = 2 ** (32-width);
    if (Math.floor(value/size) === Math.floor(n/size)) {
      match = prefix;
      best = width;
    }
  }
  return match;
}

export function compare(traces, networks, routes) {
  const lookup = new Map(networks.map(([id,name,,,,addresses]) => ['AS'+id,{id,name,addresses}]));
  const found = new Map();
  let total = 0, matched = 0;
  for (const trace of traces) {
    if (!trace.eligible) continue;
    total++;
    const seen = new Set();
    for (const {asn,ip} of trace.hops) {
      if (!lookup.has(asn) || ipv4(ip) === null) continue;
      if (!found.has(asn)) found.set(asn,{...lookup.get(asn),asn,tests:[],ips:new Map()});
      const group = found.get(asn);
      if (!seen.has(asn)) group.tests.push(trace);
      seen.add(asn);
      if (!group.ips.has(ip)) group.ips.set(ip,{ip,prefix:covering(ip,routes[group.id] || []),tests:new Set()});
      group.ips.get(ip).tests.add(trace);
    }
    if (seen.size) matched++;
  }
  const groups = [...found.values()].sort((a,b) => b.tests.length-a.tests.length || a.id-b.id);
  return {total,matched,groups};
}

export function historyURL(resource,at) {
  const end = new Date(at);
  const start = new Date(+end - 6*86400000);
  return '/routearchaeologist/#'+new URLSearchParams({q:resource,from:start.toISOString().slice(0,10),to:end.toISOString().slice(0,10),peers:10});
}
