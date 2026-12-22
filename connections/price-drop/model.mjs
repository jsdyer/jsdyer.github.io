// Keep every calculation in cents. A blank amount is unknown, including fees.
export const keys = ['refund', 'checkout', 'postage', 'delivery', 'recovered', 'reversed', 'earned', 'credit', 'clawback'];

export function cents(input) {
  const value = String(input ?? '').trim();
  if (!/^(?:[0-9]{1,8}(?:[.,][0-9]{1,2})?|[.,][0-9]{1,2})$/.test(value)) return null;
  const [whole, fraction = ''] = value.split(/[.,]/);
  return Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
}

export function compare(fields, includeCredit = true) {
  const values = {};
  const missing = [];
  for (const k of keys) {
    if (!includeCredit && (k === 'credit' || k === 'clawback')) continue;
    values[k] = cents(fields[k]);
    if (values[k] === null) missing.push(k);
  }
  if (missing.length) return {missing};
  const {refund, checkout, postage, delivery, recovered, reversed, earned, credit, clawback} = values;
  const gap = refund - checkout;
  const cash = gap - postage - delivery + recovered;
  const rewards = earned - reversed;
  const net = {keep: 0, rebuy: cash + rewards};
  if (includeCredit) net.adjust = credit - clawback;
  const best = Math.max(...Object.values(net));
  const winners = Object.keys(net).filter(k => net[k] === best);
  // A price adjustment and a return are mutually exclusive. A negative
  // ceiling means even a free return falls short of the better alternative.
  const postageLimit = gap - delivery + recovered + rewards - Math.max(0, net.adjust ?? 0);
  return {missing, values, gap, cash, rewards, net, winners, best, postageLimit};
}
