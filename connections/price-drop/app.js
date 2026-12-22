(async () => {
  'use strict';
  const $ = id => document.getElementById(id);
  const element = (tag, text, css = '') => Object.assign(document.createElement(tag), {textContent:text, className:css});
  const formatter = new Intl.NumberFormat('en-CA', {style:'currency', currency:'CAD'});
  const money = c => formatter.format(c / 100);
  const sign = c => c > 0 ? '+' + money(c) : money(c);
  const fields = [
    ['refund','purchase','Refund from seller','After deductions. Count a return label only once.'],
    ['checkout','purchase','New checkout total','Include shipping and prepaid charges.'],
    ['postage','purchase','Return cost','Postage or travel you pay separately.'],
    ['delivery','purchase','Due on arrival','Only extra charges on the replacement.'],
    ['recovered','purchase','Separate import refund','Only confirmed duty or tax refunds outside the seller’s refund.'],
    ['reversed','rewards','Taken back on return'],
    ['earned','rewards','Earned on replacement'],
    ['credit','credit','Credit offered','Use the amount the seller would refund.'],
    ['clawback','credit','Rewards lost on credit']
  ];
  const names = {keep:'Keep as is',rebuy:'Return and rebuy',adjust:'Price adjustment'};
  const offer = $('offer');
  const inputs = {};
  const output = $('drop-output');
  const warning = $('drop-warning');
  const compare = (await import('./model.mjs?v=1')).compare;
  const examples = JSON.parse($('connection-samples').textContent);
  const buttons = [];
  function paint() {
    $('drop-credit').hidden = !offer.checked;
    const raw = Object.fromEntries(fields.map(([k]) => [k, inputs[k].value]));
    const result = compare(raw, offer.checked);
    const {missing, net, gap, values, rewards, cash, winners, best, postageLimit} = result;
    for (const [key] of fields) {
      const invalid = missing.includes(key);
      inputs[key].setAttribute('aria-invalid', String(invalid));
      $('err-' + key).hidden = !invalid;
    }
    output.hidden = missing.length > 0;
    warning.hidden = !missing.length;
    if (missing.length) {
      warning.textContent = 'Check ' + fields.filter(([k]) => missing.includes(k)).map(f => f[2].toLowerCase()).join(', ') + '. Use 0 for no charge.';
      window.showComparison('Complete the comparison',warning.textContent);
      return;
    }
    const headline = winners.length > 1 ? 'Same value · ' + winners.map(k => names[k]).join(' or ') :
      winners[0] === 'keep' ? 'Keeping it costs less' : names[winners[0]] + ' · ' + money(best) + ' ahead';
    $('drop-title').textContent = headline;
    const lead = (net.adjust ?? 0) - net.rebuy;
    const line = 'Returning and rebuying ' + (net.rebuy === 0 ? 'breaks even.' :
      (net.rebuy > 0 ? 'saves ' : 'costs an extra ') + money(Math.abs(net.rebuy)) + ' including rewards.');
    const difference = offer.checked && lead && winners.length === 1 && best > 0 ?
      ' ' + (lead > 0 ? 'The credit' : 'Buying again') + ' is worth ' + money(Math.abs(lead)) + ' more than ' +
      (lead > 0 ? 'buying again.' : 'the credit.') : '';
    window.showComparison(headline, line + difference);
    const bars = $('drop-bars');
    bars.replaceChildren();
    const scale = Math.max(1,...Object.values(net).map(Math.abs));
    for (const [key, value] of Object.entries(net)) {
      const bar = element('div', '', 'option' + (value<0?' loss':''));
      const track = element('span','','track');
      const fill = element('i','');
      fill.style.width = (Math.abs(value) / scale * 50) + '%';
      track.append(fill);
      track.setAttribute('aria-hidden','true');
      bar.append(element('span',names[key]),element('strong',sign(value)),track);
      bars.append(bar);
    }
    const rows = [
      ['Refund less checkout',gap],['Return cost',-values.postage],['Due on arrival',-values.delivery],
      ['Separate import refund',values.recovered],['Cash difference',cash],['Change in rewards',rewards],['Net change',net.rebuy]
    ];
    $('drop-sums').replaceChildren(...rows.flatMap(([label,v])=>[element('dt',label),element('dd',sign(v || 0))]));
    const against = net.adjust > 0 ? 'the credit' : 'keeping it as is';
    $('break-even').textContent = postageLimit < 0 ?
      'Even with a free return, buying again trails ' + against + ' by ' + money(-postageLimit) + '.' :
      'At ' + money(postageLimit) + ' in return costs, buying again ties ' + against + '. Above that, it falls behind.';
    $('drop-compare').textContent = offer.checked ?
      'Adjustment · ' + money(values.credit) + ' credit less ' + money(values.clawback) + ' in rewards = ' + money(net.adjust) + '.' :
      'No adjustment included. Check the seller’s terms before starting a return.';
  }
  function mark(active, text) {
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===active)));
    $('drop-mode').textContent = text;
  }
  function changed() { mark(null,'Your comparison'); paint(); }
  for (const [key, group, label, note] of fields) {
    const row = element('div','','amount');
    const title = element('label',label);
    const input = Object.assign(document.createElement('input'),{
      id:'drop-'+key,type:'text',inputMode:'decimal',autocomplete:'off',spellcheck:false
    });
    title.htmlFor = input.id;
    if (note) title.append(element('small',note));
    const error = element('small','Use 0 or a positive CAD amount with up to two decimals.','error');
    error.id = 'err-'+key;
    input.setAttribute('aria-describedby',error.id);
    row.append(title, input, error);
    $('drop-'+group).append(row);
    inputs[key] = input;
    input.addEventListener('input',changed);
  }
  offer.addEventListener('change',changed);
  function load(example, button) {
    for (const [key] of fields) inputs[key].value = example?.[key] ?? (['refund','checkout'].includes(key) ? '' : '0');
    offer.checked = example?.credit != null;
    mark(button, example ? 'Example · ' + example.label : 'Your comparison');
    paint();
    if (!example) inputs.refund.focus();
  }
  for (const example of [...examples, null]) {
    const b = element('button', example?.label ?? 'Use my numbers');
    b.type='button';
    b.addEventListener('click',()=>load(example,b));
    $('drop-examples').append(b);
    buttons.push(b);
  }
  $('drop-print').addEventListener('click',()=>window.print());
  load(examples[0],buttons[0]);
  $('drop-desk').hidden=false;
})().catch(() => {
  window.showComparison('');
  document.getElementById('drop-desk').hidden = true;
  document.getElementById('drop-state').textContent = 'The calculator could not start. Reload to try again or use the mail example below.';
});
