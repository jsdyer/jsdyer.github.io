(() => {
  const get = id => document.getElementById(id);
  const controls = ['query','group','kind'].map(get);
  const guided = get('guided');
  const fold = text => text.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
  const sections = [...document.querySelectorAll('.gallery-group')];
  const rows = [...document.querySelectorAll('.instruments article')].map(node => {
    const {group,kind} = node.dataset;
    const subject = [...get('group').options].find(o => o.value===group).text;
    return {node,group,kind,guide:!!node.querySelector('.guide-link'),
      text:fold([...[...node.querySelectorAll('.instrument,small')].map(el => el.textContent),
        node.querySelector('img').alt,subject,node.querySelector('a').pathname].join(' '))};
  });
  let visible = [];
  function render(save) {
    const [query,group,kind] = controls.map(el => el.value);
    const words = fold(query).split(' ');
    visible = rows.filter(r => {
      const match = (!guided.checked || r.guide) && (!group || r.group===group) && (!kind || r.kind===kind) && words.every(w => r.text.includes(w));
      r.node.hidden = !match;
      return match;
    });
    const filtered = !!(query || group || kind || guided.checked);
    for (const section of sections) {
      section.hidden = !section.querySelector('article:not([hidden])');
      const id = section.getAttribute('aria-labelledby');
      document.querySelector('.gallery-jumps a[href="#'+id+'"]').parentElement.hidden = section.hidden;
    }
    document.querySelector('.gallery-jumps').hidden = filtered;
    get('start').textContent = filtered ? 'Featured matches' : 'Try these first';
    get('count').textContent = visible.length ? (filtered ? visible.length+' of '+rows.length+' examples' : 'Showing all '+rows.length+' examples') : 'No matches. Try fewer words or clear the filters.';
    get('random').disabled = !visible.length;
    get('clear').hidden = !filtered;
    if (save) {
      const url = new URL(location.href);
      if (guided.checked) url.searchParams.set('guided','1');
      else url.searchParams.delete('guided');
      for (const el of controls) el.value ? url.searchParams.set(el.id,el.value) : url.searchParams.delete(el.id);
      url.hash = '';
      history.replaceState(history.state,'',url);
    }
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    guided.checked = params.get('guided') === '1';
    for (const el of controls) {
      el.value = params.get(el.id) || '';
      if (!el.value) el.value = '';
    }
    render(false);
  }
  [...controls,guided].forEach(el => el.addEventListener('input',()=>render(true)));
  get('clear').onclick = () => {guided.checked=false;controls.forEach(el=>el.value='');render(true);get('query').focus();};
  get('random').onclick = () => visible[Math.floor(Math.random()*visible.length)]?.node.querySelector('a').click();
  addEventListener('pageshow',restore);
  addEventListener('popstate',restore);
  restore();
  get('filters').hidden = false;
})();
