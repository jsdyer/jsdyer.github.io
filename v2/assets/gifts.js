(() => {
  const get = key => document.getElementById('gf-' + key);
  const donors = JSON.parse(get('data').textContent);
  const donor = get('donor'), period = get('period'), recipient = get('recipient');
  const records = new URL('records/gifts/', document.currentScript.src);
  const progress = get('load');
  let currentDonor = Object.keys(donors)[0], request = 0;
  const colors = ['#9ee6c6', '#e8ba83', '#94c7e4', '#c9aadd', '#859c91'];
  const base = 'https://coolcode.ca/charityflows/';
  const currency = new Intl.NumberFormat('en-CA', {style:'currency', currency:'CAD', minimumFractionDigits:0, maximumFractionDigits:2});
  const money = cents => currency.format(cents / 100);
  const share = (amount, total) => amount > 0 && amount / total < 0.001 ? '<0.1%' : (100 * amount / total).toLocaleString('en-CA', {maximumFractionDigits:1}) + '%';
  let filing, chosen = 0, extra = -1;
  function svgElement(tag, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  }
  function showDetail(entry, isRemainder) {
    const [number, name, amount, indexed] = entry;
    const bold = document.createElement('strong');
    bold.textContent = name;
    get('detail').replaceChildren(bold, ' · ' + money(amount) + ' CAD · ' + share(amount, filing.total) + ' of matched gifts');
    const record = isRemainder ? 'Filing total less the displayed named gifts' :
      name + (number ? ' · Donee BN ' + number : ' · filed without a recognized donee number');
    get('equation').textContent = record + '. ' + money(amount) + ' ÷ ' +
      money(filing.total) + ' CAD × 100 gives ' + share(amount, filing.total) + ' of matched gifts.';
    const donee = get('donee');
    donee.hidden = !indexed;
    if (indexed) donee.href = base + '#charity=' + encodeURIComponent(number);
    else donee.removeAttribute('href');
  }
  function draw() {
    const chart = get('chart');
    chart.replaceChildren();
    get('donee').hidden = true;
    if (!filing.entries.length) {
      get('detail').textContent = 'Charity Flows could not match any positive gift entries to this return.';
      get('equation').textContent = 'The matched total is zero for this return. No share can be calculated.';
      return;
    }
    const groups = filing.entries.slice(0,3).map((entry,index) => ({entry,index}));
    if (extra >= 3) groups.push({entry:filing.entries[extra], index:extra});
    const others = filing.total - groups.reduce((sum, group) => sum + group.entry[2], 0);
    const remainderOption = recipient.querySelector('option[value="-1"]');
    if (remainderOption) remainderOption.disabled = others <= 0;
    if (others > 0) groups.push({entry:['', 'Other matched gifts', others, false], index:-1});
    const height = groups.length * 46;
    const svg = svgElement('svg', {viewBox:'0 0 142 ' + height, preserveAspectRatio:'none','aria-hidden':'true'});
    const buttons = document.createElement('div');
    buttons.className = 'gf-recipients';
    let from = (height-36)/2;
    const current = groups.find(g => g.index === chosen) || groups[0];
    groups.forEach(({entry,index}, slot) => {
      const width = 36 * entry[2] / filing.total;
      const to = slot*46 + 23 - width/2;
      const color = index < 0 ? '#82968e' : colors[slot];
      const path = svgElement('path', {d:`M8 ${from} C56 ${from},87 ${to},138 ${to} v${width} C87 ${to+width},56 ${from+width},8 ${from+width} Z`,fill:color});
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.gfIndex = index;
      button.setAttribute('aria-pressed', String(index === current.index));
      button.style.setProperty('--gf-accent',color);
      const name = document.createElement('span'), amount = document.createElement('b');
      name.textContent = entry[1]; amount.textContent = money(entry[2]);
      button.append(name, amount);
      const select = () => {
        chosen = index;
        recipient.value = String(index);
        draw();
        chart.querySelector('[data-gf-index="' + index + '"]')?.focus({preventScroll:true});
      };
      button.addEventListener('click', select);
      path.addEventListener('click', select);
      svg.append(path);
      buttons.append(button);
      from += width;
    });
    svg.append(svgElement('path', {d:`M6 ${(height-36)/2}v36`,stroke:'#e5e4c9','stroke-width':5}));
    chart.append(svg, buttons);
    showDetail(current.entry,current.index === -1);
  }
  function changePeriod() {
    filing = donors[currentDonor].periods[period.selectedIndex];
    chosen = 0;
    extra = -1;
    const end = get('summary');
    const large = document.createElement('strong');
    large.textContent = money(filing.total);
    end.replaceChildren(large, ' across ' + filing.count.toLocaleString('en-CA') + ' grouped gift ' + (filing.count===1?'entry':'entries'));
    if (!filing.entries.length) end.textContent = 'No matched gifts to display for this period.';
    recipient.replaceChildren(...filing.entries.map((entry,index) => new Option(entry[1],index)));
    if (filing.entries.length > 3) recipient.add(new Option('Other matched gifts combined', '-1'));
    recipient.disabled = !filing.entries.length;
    get('note').textContent = !filing.entries.length
      ? 'Try another period. Missing matches alone cannot tell us whether the charity gave anything.'
      : filing.entries.length <= 3
        ? 'Each ribbon leads to a reported recipient. Its width shows the share of matched gift dollars. Select a name to see the calculation.'
        : 'Wider ribbons mean larger gifts. The three largest appear first. Pick another recipient from the top ' +
          filing.entries.length + ' to see it separately. Grey combines all remaining gifts.';
    get('record').href = base + '#charity=' + currentDonor + '&period=' + filing.filing;
    get('keys').textContent = 'Donor BN ' + currentDonor + ' · Fiscal period ending ' + filing.day + '.';
    get('cra').href = filing.csv;
    get('cra').textContent = 'CRA ' + filing.filing.split('_')[1] + ' qualified-donees CSV';
    draw();
  }
  async function changeDonor() {
    const id = donor.value, item = donors[id], ticket = ++request;
    if (!item.periods) {
      period.disabled = recipient.disabled = true;
      progress.textContent = 'Loading ' + item.name + '. Still showing ' + donors[currentDonor].name + '.';
      progress.hidden = false;
      try {
        const response = await fetch(new URL(id + '.json?v=' + item.version, records));
        if (!response.ok) throw Error('Unavailable history');
        const rows = await response.json();
        if (ticket !== request) return;
        if (!Array.isArray(rows) || !rows.length || !rows.every(row => row.entries?.length && row.total > 0)) {
          throw Error('Invalid history');
        }
        item.periods = rows;
      } catch {
        if (ticket !== request) return;
        donor.value = currentDonor;
        period.disabled = recipient.disabled = false;
        progress.textContent = 'Could not load ' + item.name + '. Still showing ' + donors[currentDonor].name + '. Choose the donor again to retry.';
        return;
      }
    }
    currentDonor = id;
    progress.hidden = true;
    period.disabled = false;
    const dates = item.periods.map(row => row.day);
    period.replaceChildren(...item.periods.map((row,index) =>
      new Option(dates.indexOf(row.day) === dates.lastIndexOf(row.day) ? row.day :
        row.day + ' · return ' + (index - dates.indexOf(row.day) + 1), index)));
    changePeriod();
  }
  donor.disabled = period.disabled = false;
  donor.addEventListener('change',changeDonor);
  period.addEventListener('change',changePeriod);
  recipient.addEventListener('change', () => {
    chosen = Number(recipient.value);
    if (chosen >= 3) extra = chosen;
    draw();
  });
  changeDonor();
})();
