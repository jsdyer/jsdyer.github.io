// NRCan publishes tenths of a kWh per 100 km. Round once for the receiving control.
export function session(rate, km) {
  if (!Number.isFinite(rate) || rate<=0 || Math.abs(rate*10-Math.round(rate*10))>1e-7)
    throw Error('This record has no usable battery-electric rating.');
  if (!Number.isInteger(km) || km<1 || km>1000) throw Error('Enter 1 to 1,000 whole kilometres.');
  const tenth=Math.round(Math.round(rate*10)*km/100);
  if (tenth<1 || tenth>1500) throw Error('Choose a shorter trip. The planner accepts up to 150 kWh per session.');
  return tenth/10;
}
export function vehicles(rows, year) {
  if (!Array.isArray(rows)) return [];
  return rows.filter(v=>v && v.year===year && v.kind==='electric' &&
    Number.isFinite(v.electric) && v.electric>0 && v.id && v.model && v.make)
    .sort((a,b)=>a.make.localeCompare(b.make,'en-CA') || a.model.localeCompare(b.model,'en-CA'));
}
export function plans(model, months, edition, kwh) {
  const scenarios=['evening','overnight'].map(key=>{
    const hash='#'+key+'&kwh='+kwh.toFixed(1);
    const preset=model.preset(hash);
    if (!preset || preset.kwh!==kwh || preset.start!==(key==='overnight'?0:17) ||
        preset.duration!==2 || preset.mode!=='add') throw Error('Check the matching charge times in Tariff Bench.');
    const bill=model.compare(months,preset,edition);
    if (!Number.isInteger(bill.sessions) || bill.sessions<=0 ||
        Math.abs(bill.sessions*kwh-bill.changed)>1e-6 ||
        !['tou','tier','ulo'].every(code=>Number.isFinite(bill.costs[code]) && bill.costs[code]>=0)) throw Error('Incomplete month.');
    const cents=Object.fromEntries(['tou','tier','ulo'].map(c=>[c,Math.round(bill.costs[c]*100)]));
    const cheapest=Math.min(...Object.values(cents));
    return {hash,bill,cents,cheapest};
  });
  const [pm,am]=scenarios;
  if (am.bill.sessions!==pm.bill.sessions || Math.abs(pm.bill.total-am.bill.total)>1e-6)
    throw Error('Charge quantities differ. Compare the examples in Tariff Bench directly.');
  return {pm,am,delta:pm.cheapest-am.cheapest};
}
