// Look up a reviewed tool ID only. Never carry a source page's search or form data.
(() => {
  const byId = id => document.getElementById(id);
  const section = byId('tool-paths');
  if (!section) return;
  const [tools, groups] = JSON.parse(byId('path-data').textContent);
  const field = byId('path-query');
  const reset = byId('path-clear');
  const choices = byId('path-choices');
  const status = byId('path-count');
  const view = byId('path-view');
  const examples = [...document.querySelectorAll('#together article[data-from][data-to]')];
  const fold = text => text.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()
    .replace(/[^\p{N}\p{L}]+/gu,' ').trim();
  const el = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  const link = (title, url) => {
    const a = el('a', title);
    a.href = url;
    a.referrerPolicy = 'no-referrer';
    return a;
  };
  const index = Object.entries(tools).map(([id,[name,,hint]]) => {
    const paths = Object.keys(groups).filter(label => groups[label].includes(id));
    const matches = examples.filter(a => a.dataset.from === id || a.dataset.to === id);
    const topics = matches.map(a => a.querySelector('h3').textContent + ' ' + a.dataset.topics);
    return {id, name, paths, matches, title:fold(name), text:fold([id,name,hint,...paths,...topics].join(' '))};
  });
  const lookup = new Map(index.map(tool => [tool.id,tool]));
  const starters = ['datadrawer','priceatlas','carecompass','weatherarchive','planetpapers'];
  function search() {
    view.replaceChildren();
    choices.replaceChildren();
    const term = fold(field.value);
    const words = term.split(' ');
    const rank = t => t.title === term || t.id === term ? 0 : t.title.startsWith(term) ? 1 :
                      t.title.includes(term) || t.id.includes(term) ? 2 : 3;
    const results = term ? index.filter(t => words.every(w => t.text.includes(w)))
      .sort((a,b) => rank(a)-rank(b) || a.name.localeCompare(b.name,'en')) :
      starters.map(id => lookup.get(id)).filter(Boolean);
    for (const t of results.slice(0,8)) choices.append(link(t.name, '#tool='+t.id));
    reset.hidden = !field.value;
    status.textContent = !term ? 'Search all ' + index.length + ' tools or try a starting point above.' :
      !results.length ? 'No tools found. Try a shorter name or another topic.' :
      results.length > 8 ? 'Showing 8 of ' + results.length + ' tools. Type more to narrow the list.' :
      results.length + (results.length === 1 ? ' tool found.' : ' tools found.');
  }
  function show(tool) {
    choices.replaceChildren();
    view.replaceChildren();
    reset.hidden = false;
    field.value = tool.name;
    status.textContent = '';
    const [name, url,, install] = tools[tool.id];
    const heading = el('h3', name);
    heading.tabIndex = -1;
    const start = el('div');
    start.className = 'path-start';
    start.append(heading, link(install ? 'View on GitHub ↗' : 'Open tool →', url));
    view.append(start);
    // Show every documented transfer with its actual direction, including
    // cases where this tool only receives the result.
    if (tool.matches.length) {
      view.append(el('h4', 'Carry a result between tools'));
      const list = el('div');
      list.className = 'path-grid transfers';
      for (const article of tool.matches) {
        const {from,to} = article.dataset;
        const card = el('article');
        const a = link('See the steps ↓', '#'+article.id);
        const question = article.querySelector('h3').textContent;
        a.setAttribute('aria-label', 'See the steps for “'+question+'”');
        const example = article.querySelector('div a:last-child');
        const actions = el('div');
        actions.append(a,link(example.textContent,example.getAttribute('href')));
        card.append(el('strong',question),el('span',tools[from][0]+' → '+tools[to][0]),actions);
        list.append(card);
      }
      view.append(list);
    }
    const seen = new Set([tool.id]);
    const fresh = el('div');
    for (const label of tool.paths) {
      const grid = el('div');
      grid.className = 'path-grid';
      for (const id of groups[label]) {
        if (seen.has(id)) continue;
        seen.add(id);
        const [title,href,hint,download] = tools[id];
        const card = el('div');
        const next = link('Related tools →','#tool='+id);
        next.setAttribute('aria-label','Related tools for '+title);
        card.append(link(title+(download ? ' · GitHub ↗' : ''),href),el('span',hint),next);
        grid.append(card);
      }
      if (grid.childElementCount) fresh.append(el('h5',label), grid);
    }
    if (fresh.childElementCount) {
      view.append(el('h4','Explore related tools'), el('p','These links open a fresh search. Your selections stay here.'),fresh);
    }
    heading.focus({preventScroll:true});
    section.scrollIntoView({block:'start'});
  }
  function sync() {
    const hash = location.hash;
    if (hash.startsWith('#tool=')) {
      const id = hash.slice(6);
      const parent = new Map(/*MERGED_IDS*/[]).get(id);
      const tool = lookup.get(parent || id);
      if (tool) return show(tool);
      field.value = '';
      search();
      status.textContent = 'Tool not found. Choose a starting point above.';
      return;
    }
    if (!hash || hash === '#tool-paths') {
      field.value = '';
      search();
    }
  }
  function edit() {
    if (location.hash) history.replaceState(history.state,'',location.pathname+location.search);
    search();
  }
  field.addEventListener('input', edit);
  field.addEventListener('keydown',event => {
    if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      choices.firstElementChild?.click();
    }
  });
  reset.addEventListener('click', () => { field.value = ''; edit(); field.focus(); });
  window.addEventListener('hashchange',sync);
  section.hidden = false;
  search();
  sync();
})();
