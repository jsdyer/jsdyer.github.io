(async () => {
  const root = document.getElementById('explorer');
  const node = (tag, text = '', cls = '') => Object.assign(document.createElement(tag), {textContent: text, className: cls});
  const link = (label, href) => Object.assign(node('a', label), {href});
  const date = value => new Date(value).toLocaleDateString('en-CA', {year:'numeric', month:'short', day:'numeric', timeZone:'UTC'});
  const count = (n, noun) => n.toLocaleString('en-CA') + ' ' + noun + (n === 1 ? '' : 's');
  const json = async path => {
    const response = await fetch(path);
    if (!response.ok) throw Error(path);
    return response.json();
  };
  const ballot = (b, day = '') => '#' + new URLSearchParams({session:b.session, bill:b.bill, ...(day ? {day} : {})});
  const roll = (b, number = '') => '/voterecord/#' + new URLSearchParams({q:[b.session, b.bill, number && '#' + number].filter(Boolean).join(' ')});
  const billPage = b => '/billclock/?' + new URLSearchParams({group:b.session, q:b.bill}) + '#matches';
  const style = Object.assign(document.createElement('link'), {rel:'stylesheet', href:'chart.css'});
  document.head.append(style);
  root.replaceChildren(node('p', 'Matching bill numbers and sessions in the two saved files…'));
  try {
    const [{elapsed, key, matchBills, timeline}, index, {votes}, status] = await Promise.all([
      import('./model.mjs'), json('/billclock/data/index.json'), json('/voterecord/data/divisions.json'),
      json('/voterecord/data/status.json')
    ]);
    const sessions = new Set(votes.map(v => v.session));
    const groups = index.groups.filter(g => sessions.has(g.label));
    const records = await Promise.all(groups.map(g => {
      if (!/^group-\d+\.json$/.test(g.file)) throw Error('Unknown session file');
      return json('/billclock/data/' + g.file);
    }));
    const bills = matchBills(records.flat(), votes);
    const byId = new Map(bills.map(b => [b.id, b]));
    const edition = node('small', 'Bill Clock checked ' + date(index.checked_at) + ' · Vote Record checked ' +
      date(status.checked_at) + '. House votes in the file cover session' + (sessions.size === 1 ? ' ' : 's ') + [...sessions].join(', ') + '.');
    if (!bills.length) {
      showComparison('No exact matches in these editions.', 'Open either tool above to explore its records separately.');
      root.replaceChildren(edition);
      return;
    }
    const examples = node('div');
    examples.id = 'bv-examples';
    const select = node('select');
    select.id = 'bv-bill';
    for (const b of bills) select.add(new Option(b.bill + ' · ' + b.title + ' · ' + count(b.votes.length, 'vote') + ' · ' + b.session, b.id));
    const label = node('label', 'Explore all ' + count(bills.length, 'matched bill') + ' by number of recorded votes');
    label.htmlFor = select.id;
    const results = node('div');
    results.id = 'bv-results';
    const pick = b => {location.hash = ballot(b);};
    const starters = [['45-1/C-5','One Canadian Economy'], ['45-1/S-210','Ukrainian Heritage Month'],
      ['45-1/C-241','Flood and drought forecasting']];
    const buttons = new Map();
    function shortcut(b, label) {
      if (!b || buttons.has(b.id)) return;
      const button = node('button', label + ' · ' + b.bill);
      button.onclick = () => pick(b);
      buttons.set(b.id, button);
      examples.append(button);
    }
    for (const [id, name] of starters) shortcut(byId.get(id), name);
    shortcut(bills[0], 'Most recorded votes');
    select.onchange = () => pick(byId.get(select.value));
    root.replaceChildren(examples, label, select, edition, results);

    function motion(b, v) {
      const card = node('article', '', 'bv-motion');
      const [yes, no, paired] = v.totals;
      const result = v.outcome === 'Negatived' ? 'Motion rejected' :
        v.outcome === 'Agreed To' ? 'Motion agreed to' : v.outcome;
      card.append(node('h3', 'Division ' + v.number + ' · ' + result), node('p', v.subject));
      const bar = node('div', '', 'bv-tally');
      bar.setAttribute('aria-hidden', 'true');
      for (const [n, css] of [[yes,'bv-yes'], [no,'bv-no']]) {
        const part = node('span', '', css);
        part.style.flex = String(n);
        bar.append(part);
      }
      const tally = node('p');
      tally.append(node('span', yes + ' yea', 'bv-text-yes'), ' · ', node('span', no + ' nay', 'bv-text-no'), ' · ' + paired + ' paired');
      const links = node('div', '', 'bv-links');
      links.append(link('See individual MPs’ votes', roll(b, v.number)),
        link('Official House division ' + v.number, 'https://www.ourcommons.ca/members/en/votes/' + b.session.replace('-', '/') + '/' + v.number));
      if (yes + no) card.append(bar);
      card.append(tally, links);
      return card;
    }

    function render(jump) {
      const params = new URLSearchParams(location.hash.slice(1));
      const requested = params.has('session') || params.has('bill');
      const b = requested ? byId.get(key(params.get('session'), (params.get('bill') || '').toUpperCase())) : byId.get('45-1/C-5') || bills[0];
      for (const [id, button] of buttons) button.setAttribute('aria-pressed', String(id === b?.id));
      results.replaceChildren();
      if (!b) {
        select.selectedIndex = -1;
        showComparison('This bill and session have no exact match here.', 'Choose a bill below. Missing coverage cannot tell us whether MPs voted.');
        return;
      }
      select.value = b.id;
      const days = timeline(b);
      const voting = days.filter(d => d.votes.length);
      const selected = params.get('day');
      const chosen = selected === 'all' ? [...voting].reverse() : [voting.find(d => d.date === selected) || voting.at(-1)];
      const [,,type, status, first, assent] = b.row;
      const duration = elapsed(first, assent);
      const outcome = assent ? 'Royal assent on ' + date(assent) + (duration === null ? '.' : ', ' + count(duration, 'calendar day') + ' after first reading.') :
        'No assent date in this edition. Recorded status · ' + status + '.';
      const agreed = b.votes.filter(v => v.outcome === 'Agreed To').length;
      const rejected = b.votes.filter(v => v.outcome === 'Negatived').length;
      const other = b.votes.length - agreed - rejected;
      const breakdown = agreed + ' agreed to, ' + rejected + ' rejected' + (other ? ', ' + other + ' with another outcome' : '');
      showComparison(b.bill + ' · ' + b.title, outcome + ' MPs voted on ' + count(b.votes.length, 'question') +
        ' over ' + count(voting.length, 'voting day') + ' (' + breakdown + ').');
      const chart = node('section');
      chart.append(node('h2', 'When did MPs vote?'), node('p', type + ' · Session ' + b.session));
      const links = node('div', '', 'bv-links');
      links.append(link('Stages in Bill Clock', billPage(b)), link('All matching votes', roll(b)),
        link('Official bill history', 'https://www.parl.ca/legisinfo/en/bill/' + b.session + '/' + b.bill.toLowerCase()));
      chart.append(links);
      const start = days[0].date;
      const span = elapsed(start, days.at(-1).date);
      chart.append(node('p', 'Each dot shows calendar days since ' + date(start) + ', the first event shown. Choose a vote count to see the questions below.'));
      for (const d of days) {
        const n = elapsed(start, d.date);
        const row = node('div', '', 'bv-day');
        const label = node('div', date(d.date));
        label.append(node('br'), node('small', 'Day ' + n));
        const track = node('div', '', 'bv-track');
        track.setAttribute('aria-hidden','true');
        const fill = node('div', '', 'bv-fill');
        fill.style.width = (span ? 100 * n / span : 0) + '%';
        track.append(fill);
        const stages = node('div', d.stages.join(' · '));
        if (d.votes.length) {
          const a = link(count(d.votes.length, 'House vote') + (chosen.length === 1 && chosen[0] === d ? ' · showing below' : ' →'), ballot(b, d.date));
          a.setAttribute('aria-label', count(d.votes.length, 'House vote') + ' on ' + date(d.date));
          stages.append(a);
        }
        row.append(label, track, stages);
        chart.append(row);
      }
      const details = node('section', '', 'bv-votes');
      const heading = node('h2', chosen.length === 1 ? 'House votes on ' + date(chosen[0].date) : 'All recorded House votes');
      heading.tabIndex = -1;
      details.append(heading);
      if (selected && selected !== 'all' && chosen[0].date !== selected)
        details.append(node('p','That voting date is unavailable. Showing the latest matching day.'));
      if (chosen.length < voting.length) details.append(link('Show all ' + count(b.votes.length,'vote') + ' across every date', ballot(b, 'all')));
      details.append(node('p','Each bar divides the yea and nay votes on one question. Paired members are listed separately. The newest divisions appear first.'));
      for (const day of chosen) {
        if (chosen.length > 1) details.append(node('h3', date(day.date)));
        for (const v of day.votes) details.append(motion(b,v));
      }
      const back = node('button', 'Choose another bill');
      back.onclick = () => {select.focus(); select.scrollIntoView({block:'center'});};
      details.append(back);
      results.append(chart, details);
      if (jump && selected) focusVotes();
    }
    function focusVotes() {
      const heading = results.querySelector('.bv-votes h2');
      heading.focus({preventScroll:true});
      heading.scrollIntoView({block:'start'});
    }
    // A repeated day link (including one in the worked example) fires no hashchange.
    document.addEventListener('click', event => {
      const a = event.target.closest('a[href]');
      if (!a || event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
          a.href !== location.href || !new URLSearchParams(a.hash.slice(1)).has('day') ||
          !results.querySelector('.bv-votes h2')) return;
      event.preventDefault();
      focusVotes();
    });
    window.addEventListener('hashchange', () => render(true));
    render(false);
  } catch {
    showComparison('The two saved files could not be compared.', 'Open either tool above to inspect its records, or try this comparison again later.');
    root.replaceChildren();
  }
})();
