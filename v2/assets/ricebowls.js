(() => {
  const el = id => document.getElementById('rb-' + id);
  const count = el('servings'), stock = el('stock');
  const dollars = cents => '$' + (Math.round(cents) / 100).toFixed(2);
  const link = new URL(el('link').href);
  function update() {
    const n = count.valueAsNumber;
    const pantry = stock.checked ? 150 : 0;
    const bags = Math.ceil((150*n-pantry)/750), dozens = Math.ceil(n/6);
    // Price a bowl in 1/1200 cents so rounding only happens at display time.
    const cost = 954*45 + 478*200 + 418*240;
    const total = 954 + dozens*478 + bags*418;
    el('number').textContent = n;
    el('less').disabled = n === Number(count.min);
    el('more').disabled = n === Number(count.max);
    el('dishes').replaceChildren(...Array.from({length:n}, (_,i) => {
      const bowl = document.createElementNS('http://www.w3.org/2000/svg','use');
      bowl.setAttribute('href','#rb-bowl');
      bowl.setAttribute('x',38+i%4*75);
      bowl.setAttribute('y',37+Math.floor(i/4)*74);
      return bowl;
    }));
    el('tray').setAttribute('aria-label',n + (n === 1 ? ' bowl' : ' bowls') + ' on the tray');
    el('eggs-label').textContent = 'Eggs × ' + dozens + ' doz';
    el('eggs').textContent = dollars(dozens*478);
    el('bags').textContent = 'Veg × ' + bags + (bags === 1 ? ' bag' : ' bags');
    el('veg').textContent = dollars(bags*418);
    el('sum').textContent = dollars(total);
    el('used').textContent = dollars(cost*n/1200);
    el('unit').textContent = dollars(cost/1200);
    const eggs = dozens*12 - n*2, veg = pantry + bags*750 - n*150;
    el('left').textContent = 'Left over after serving · ' + (2000-75*n).toLocaleString('en-CA') +
      ' g of rice, ' + eggs + ' eggs and ' + veg + ' g of vegetables.';
    const extra = (eggs ? 0 : 478) + (veg ? 0 : 418);
    const item = !eggs && !veg ? 'eggs and vegetables' : !eggs ? 'eggs' : 'vegetables';
    const note = extra ? 'One more bowl needs another ' + dollars(extra) + ' for ' + item + '.' :
      'You can serve another bowl without buying anything else.';
    el('story').textContent = dollars(total) + ' at checkout. ' + note;
    link.searchParams.set('portions',n);
    el('link').href = link.href;
    el('link').textContent = stock.checked ? 'Open Meal Receipt and enter pantry stock' : 'Plan this meal in Meal Receipt';
  }
  el('controls').hidden = false;
  el('controls').addEventListener('input',update);
  el('less').onclick = () => { count.stepDown(); update(); };
  el('more').onclick = () => { count.stepUp(); update(); };
  update();
})();
