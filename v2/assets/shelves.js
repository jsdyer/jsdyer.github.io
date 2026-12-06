// Day-based rotation stays still while someone is reading. The button cycles the whole list.
(() => {
  const list = document.getElementById('example-questions');
  const more = document.getElementById('more-questions');
  const pools = JSON.parse(document.getElementById('question-pool').textContent);
  const slots = ['answer', 'tool', 'fact', 'tool'];
  const count = Object.values(pools).reduce((n, pool) => n + pool.length, 0);
  let day = Math.floor(Date.now() / 86400000);
  function show() {
    const used = new Set();
    const cards = [];
    const offsets = {answer: day, tool: day * 2, fact: day};
    for (const slot of slots) {
      // Fall back to another collection when a pool is small or two
      // different questions share the same destination.
      for (const kind of new Set([slot, ...Object.keys(pools)])) {
        const pool = pools[kind];
        let item;
        for (let n = 0; n < pool.length; n++) {
          const candidate = pool[offsets[kind]++ % pool.length];
          if (!used.has(candidate[0])) { item = candidate; break; }
        }
        if (!item) continue;
        const [url, label, title] = item;
        used.add(url);
        const card = document.createElement('li');
        const link = document.createElement('a');
        link.href = url;
        const source = document.createElement('small');
        source.textContent = label;
        const question = document.createElement('strong');
        question.textContent = title;
        link.append(source, question);
        card.append(link);
        cards.push(card);
        break;
      }
    }
    list.replaceChildren(...cards);
  }
  if (count > slots.length) {
    show();
    more.hidden = false;
    more.addEventListener('click', () => { day++; show(); });
  }
  // A fragment can arrive before the collapsed terminal example is opened.
  function reveal() {
    if (location.hash === '#run' || location.hash === '#get-started') {
      const example = document.getElementById('run');
      example.open = true;
      example.scrollIntoView();
    }
  }
  addEventListener('hashchange', reveal);
  reveal();
})();

// Keep the first three editorial links in the page. Load only the small index
// on the first click, then request just the three images the reader chooses.
(() => {
  const button = document.querySelector('[data-gallery]');
  if (!button) return;
  // Switching exhibits can change the page address before the first click.
  const index = new URL(button.dataset.gallery, document.baseURI);
  const heading = document.getElementById('recent-visuals-title');
  const original = heading.textContent;
  const controls = button.parentElement;
  const links = [...controls.parentElement.querySelectorAll('a')];
  const status = controls.querySelector('[role=status]');
  let choices, start = 0;
  controls.hidden = false;
  button.addEventListener('click', async () => {
    if (button.getAttribute('aria-busy') === 'true') return;
    button.setAttribute('aria-busy', 'true');
    try {
      if (!choices) {
        status.textContent = 'Loading examples…';
        const response = await fetch(index);
        if (!response.ok) throw new Error('Gallery unavailable');
        choices = await response.json();
      }
      start = (start + links.length) % choices.length;
      const next = links.map((_, i) => choices[(start + i) % choices.length]);
      links.forEach((link, i) => {
        const card = next[i];
        link.href = card.href;
        link.querySelector('img').src = '/assets/visual-data-tools/' + card.image;
        link.querySelector('small').textContent = card.project;
        link.querySelector('strong').textContent = card.title;
      });
      heading.textContent = start ? 'Explore the visual gallery' : original;
      status.textContent = next.map(card => card.project.split(' · ')[0]).join(' · ');
    } catch {
      status.textContent = 'Couldn’t load more examples. Try again or open the full gallery.';
    } finally {
      button.removeAttribute('aria-busy');
    }
  });
})();
