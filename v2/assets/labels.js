(() => {
  const panel = document.getElementById('dd-labels');
  if (!panel) return;
  const field = key => panel.querySelector('#ml-' + key);
  const product = field('product'), tag = field('tag');
  const records = JSON.parse(field('data').textContent);
  const layers = [...panel.querySelectorAll('[data-ml-layer]')];
  let layer = 0, start = null, skipClick = false;
  const titles = ['Ingredients or materials', 'Processing', 'Ownership'];

  function selectLayer(index) {
    layer = index;
    const item = records.find(record => record.id === product.value);
    const key = layers[index].dataset.mlLayer;
    panel.dataset.mlFace = key;
    for (const button of field('grid').querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.id === product.value && button.dataset.key === key));
    }
    field('side-title').textContent = 'Compare ' + titles[index].toLowerCase() + ' across products';
    field('side-rows').replaceChildren(...records.flatMap(record => {
      const name = document.createElement('dt');
      name.textContent = record.name;
      const finding = document.createElement('dd');
      finding.textContent = record[key] || 'No finding in the reviewed sources.';
      for (const i of record.citations[key] || []) {
        const link = document.createElement('a');
        link.href = record.sources[i][1];
        link.textContent = record.sources[i][0] +
          (record.needsReview.includes(i) ? ' (needs review)' : '');
        finding.append(' ', link);
        if (record.reviewNotes[i]) finding.append(' ' + record.reviewNotes[i]);
      }
      return [name, finding];
    }));
    field('counter').textContent = 'Layer ' + (index + 1) + ' of ' + layers.length;
    field('heading').textContent = titles[index];
    field('evidence').textContent = item[key] || 'The product sources leave this layer undocumented.';
    const citations = item.citations[key] || [];
    field('layer-sources').replaceChildren(...citations.map(i => {
      const [name, url] = item.sources[i];
      const link = document.createElement('a');
      link.href = url;
      link.textContent = name;
      if (item.needsReview.includes(i)) link.append(' (source check needs review)');
      return link;
    }));
    const descriptions = ['ingredient or materials', 'processing', 'ownership'];
    field('citation-note').textContent = citations.length
      ? 'The linked evidence documents this '+descriptions[index]+' claim.'
      : 'The reviewed sources give no '+descriptions[index]+' finding for this product.';
    for (const note of new Set(citations.map(i => item.reviewNotes[i]).filter(Boolean))) {
      field('citation-note').append(' '+note);
    }
    field('sheet').textContent = titles[index];
    tag.setAttribute('aria-label', 'Peel label to ' + titles[(index + 1) % layers.length].toLowerCase());
    for (const [i, button] of layers.entries()) button.setAttribute('aria-pressed', String(i === index));
  }

  function showProduct() {
    const item = records.find(record => record.id === product.value);
    const art = field('art-' + item.id) || field('art-default');
    for (const image of tag.querySelectorAll('.ml-stamp g')) {
      image.toggleAttribute('hidden', image !== art);
    }
    field('name').textContent = item.name;
    field('claim').textContent = item.claim;
    field('record').href = 'https://coolcode.ca/maplelabel/records/' + item.id + '/';
    field('sources').replaceChildren(...item.sources.map(([name, url]) => {
      const li = document.createElement('li'), a = document.createElement('a');
      a.href = url; a.textContent = name; li.append(a); return li;
    }));
    selectLayer(layer);
  }

  function turn() {
    selectLayer((layer + 1) % layers.length);
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      tag.querySelector('.ml-paper').animate([{transform:'rotate(-4deg) translate(-4px,2px)'},{transform:'rotate(0)'}],{duration:240,easing:'ease-out'});
    }
  }

  tag.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    skipClick = false;
    start = {x:event.clientX, y:event.clientY};
    tag.setPointerCapture(event.pointerId);
  });
  tag.addEventListener('pointermove', event => {
    if (!start || !tag.hasPointerCapture(event.pointerId)) return;
    const travel = Math.hypot(event.clientX-start.x, event.clientY-start.y);
    tag.style.setProperty('--ml-fold', Math.min(62,18+travel) + 'px');
  });
  tag.addEventListener('pointerup', event => {
    if (!start) return;
    const travel = Math.hypot(event.clientX-start.x, event.clientY-start.y);
    start = null; tag.style.removeProperty('--ml-fold');
    if (travel >= 16) { turn(); skipClick = true; }
  });
  tag.addEventListener('pointercancel', () => { start = null; skipClick = true; tag.style.removeProperty('--ml-fold'); });
  tag.addEventListener('click', event => {
    if (event.detail && skipClick) { skipClick=false; return; }
    turn();
  });
  product.addEventListener('change', showProduct);
  layers.forEach((button,index) => {
    button.disabled = false; button.addEventListener('click', () => selectLayer(index));
  });
  tag.disabled = product.disabled = false;
  field('peel-hint').textContent = 'Tap or drag to peel';
  for (const item of records) {
    const row = field('grid').insertRow();
    const name = document.createElement('th');
    name.scope = 'row';
    name.textContent = item.name;
    row.append(name);
    layers.forEach((button, index) => {
      const key = button.dataset.mlLayer;
      const choice = document.createElement('button');
      const known = Boolean(item[key] && item.citations[key]?.length);
      choice.type = 'button';
      choice.dataset.id = item.id;
      choice.dataset.key = key;
      choice.dataset.known = String(known);
      choice.textContent = known ? '✓' : '–';
      choice.setAttribute('aria-label', item.name + ', ' + titles[index] + ', ' +
        (known ? 'source available' : 'no finding'));
      choice.addEventListener('click', () => {
        product.value = item.id;
        layer = index;
        showProduct();
        product.focus({preventScroll:true});
        product.scrollIntoView({block:'center',behavior:'instant'});
      });
      row.insertCell().append(choice);
    });
  }
  field('compare').hidden = false;
  showProduct();
})();
