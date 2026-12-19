(() => {
  const panel = document.getElementById('dd-fixorreplace');
  const get = id => panel.querySelector('#fr-' + id);
  const money = n => '$' + n.toLocaleString('en-CA');
  function draw() {
    const quote = +get('quote').value, years = +get('life').value, saving = +get('power').value;
    const oldAnnual = 90, newAnnual = oldAnnual - saving, perYear = 1200 / 10;
    const repair = quote + years * oldAnnual;
    const replace = years * (perYear + newAnnual);
    const life = years + (years === 1 ? ' year' : ' years');
    for (const [key, text] of [['quote', money(quote)], ['life', life], ['power', money(saving) + '/yr']]) {
      get(key + '-out').value = text;
      get(key).setAttribute('aria-valuetext', text);
    }
    get('note').textContent = money(quote);
    get('period').textContent = 'Cost of ' + life + ' of use';
    for (const [id, cost] of [['old', repair], ['new', replace]]) {
      get(id).textContent = money(cost);
      get(id + '-bar').style.width = (100 * cost / Math.max(repair, replace)) + '%';
    }
    get('result').textContent = repair === replace ? 'Both cost ' + money(repair) + '.' :
      (repair < replace ? 'Repairing' : 'Replacing') + ' costs ' + money(Math.abs(repair - replace)) + ' less.';
    get('even').textContent = money(years * (perYear - saving));
    get('sum').textContent = 'Repair costs ' + money(quote) + ' + ' + years + ' × ' + money(oldAnnual) +
      '. Replacement costs ' + years + ' × (' + money(perYear) + ' + ' + money(newAnnual) + ').';
  }
  get('reset').onclick = () => {
    for (const input of panel.querySelectorAll('input')) input.value = input.defaultValue;
    draw();
  };
  for (const control of panel.querySelectorAll('input,button')) control.disabled = false;
  panel.addEventListener('input', draw);
  draw();
})();
