import factDeck from './fact-deck.mjs';

const byId = id => document.getElementById(id);
let request;
function getBank() {
  if (!request) {
    request = fetch('/facts/bank.json').then(response => {
      if (!response.ok) throw new Error('Could not load the fact collection');
      return response.json();
    }).catch(error => { request = undefined; throw error; });
  }
  return request;
}

function shuffle(items) {
  const result = [...items];
  for (let end = result.length - 1; end > 0; end--) {
    const i = Math.floor(Math.random() * (end + 1));
    [result[i], result[end]] = [result[end], result[i]];
  }
  return result;
}

function setUpFeature(feature) {
  const button = byId('fact-shuffle');
  const status = byId('shuffle-status');
  const field = name => feature.querySelector('[data-feature="' + name + '"]');
  let draw;
  button.hidden = false;
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      const bank = await getBank();
      if (bank.length < 2) {
        button.hidden = true;
        return;
      }
      draw ??= factDeck(bank, bank.find(row => row.id === feature.dataset.id));
      const row = draw();
      feature.dataset.id = row.id;
      field('topic').textContent = row.topic;
      field('title').textContent = row.prompt || row.title;
      field('fact').textContent = row.fact;
      field('edition').textContent = row.snapshot;
      field('link').href = row.permalink;
      field('record').href = row.record;
      field('record').textContent = row.toolName ? 'Open in ' + row.toolName : 'CoolCode record';
      field('source').href = row.source;
      field('source').textContent = row.publisher;
      const evidence = row.evidence.slice(0, 2).map(item => {
        const li = document.createElement('li');
        const label = document.createElement('span');
        const value = document.createElement('strong');
        label.textContent = item.label;
        value.textContent = item.value;
        li.append(label, value);
        return li;
      });
      field('evidence').replaceChildren(...evidence);
      status.className = 'sr-only';
      status.textContent = row.prompt || row.title;
    } catch {
      status.className = '';
      status.textContent = 'Couldn’t load another fact. Try again or choose a subject below.';
    } finally {
      button.disabled = false;
    }
  });
}

const normalise = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
function setUpLibrarySearch(section) {
  const input = byId('library-query');
  const count = byId('library-count');
  const matches = byId('library-matches');
  let index, revision = 0;
  async function search() {
    const current = ++revision;
    const words = normalise(input.value).trim().split(/\s+/).filter(Boolean);
    matches.replaceChildren();
    count.textContent = '';
    if (!words.length) return;
    try {
      index ??= (await getBank()).map(row => ({
        row, text: normalise([row.toolName, row.topic, row.title, row.fact, row.publisher, row.prompt, row.question, ...row.evidence.map(e => e.label)].join(' ')),
      }));
    } catch {
      if (current === revision) count.textContent = 'Search is unavailable. Browse by subject below.';
      return;
    }
    if (current !== revision) return;
    const results = index.filter(item => words.every(word => item.text.includes(word)));
    count.textContent = results.length === 1 ? '1 matching fact' : results.length + ' matching facts';
    for (const {row} of results) {
      const li = document.createElement('li');
      const link = document.createElement('a');
      link.href = row.permalink;
      link.textContent = row.fact;
      const tool = document.createElement('strong');
      tool.textContent = row.toolName || row.topic;
      li.append(tool, ' · ', link);
      matches.append(li);
    }
  }
  section.hidden = false;
  input.addEventListener('input', search);
  window.addEventListener('pageshow', search);
}

function setUpSearch(search) {
  const input = byId('fact-search');
  const count = byId('fact-count');
  const group = byId('question-group');
  const params = new URLSearchParams(location.search);
  if (group && params.has('tool')) input.value = params.get('tool');
  const kinds = document.querySelector('.question-tips');
  let selected = 'all';
  function selectKind() {
    const query = new URLSearchParams(location.search);
    selected = ['try', 'explore', 'answers'].find(key => query.get(key) === '1') || 'all';
    for (const link of kinds.querySelectorAll('a')) {
      if (link.dataset.kind === selected) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
      const url = new URL(link.href);
      if (params.has('tool')) url.searchParams.set('tool', params.get('tool'));
      link.href = url.href;
    }
    filter();
  }
  const cards = Array.from(document.querySelectorAll('[data-fact-card]'), node => ({
    node, text: normalise(node.textContent + ' ' + (node.dataset.terms || '')),
  }));
  const filter = () => {
    const words = normalise(input.value).trim().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const {node, text} of cards) {
      const tool = node.matches('.tool-question');
      const wrongKind = kinds && ((selected === 'try' && !node.querySelector('.try-label')) ||
        (selected === 'explore' && !tool) || (selected === 'answers' && tool));
      node.hidden = Boolean(wrongKind) || Boolean(group?.value && node.dataset.group !== group.value) || !words.every(word => text.includes(word) ||
        (search.dataset.factSearch === 'questions' && word.length > 4 && word.endsWith('s') && text.includes(word.slice(0,-1))));
      if (!node.hidden) visible++;
    }
    count.textContent = visible + ' of ' + cards.length + (search.dataset.factSearch === 'questions' ? ' questions' : ' facts');
    byId('fact-empty').hidden = visible > 0;
  };
  // Copy the permanent evidence URL without carrying over a search or tracking query.
  for (const {node} of cards) {
    if (node.matches('.reader-question')) continue;
    const link = node.querySelector('h3 a');
    const url = new URL(link.href);
    url.search = '';
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'copy-fact';
    copy.textContent = 'Copy fact link';
    copy.setAttribute('aria-label', 'Copy fact link for ' + link.textContent);
    const result = document.createElement('span');
    result.setAttribute('role', 'status');
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(url.href);
        result.textContent = 'Link copied';
      } catch {
        const field = document.createElement('input');
        field.readOnly = true;
        field.setAttribute('aria-label', 'Select and copy this fact link');
        field.value = url.href;
        result.replaceChildren(field);
        field.select();
      }
    };
    node.querySelector('.proof-links').append(copy, result);
  }
  function openLinkedFact() {
    const target = document.getElementById(location.hash.slice(1));
    if (!target?.matches('[data-fact-card]')) return;
    if (target.hidden) {
      input.value = '';
      filter();
      target.scrollIntoView();
    }
    const details = target.querySelector('details');
    if (details) details.open = true;
  }
  window.addEventListener('hashchange', openLinkedFact);
  openLinkedFact();
  search.hidden = false;
  if (kinds) {
    kinds.hidden = false;
    // Keep the reader's text and subject in place when switching types.
    // Only the public category goes into history, never a typed search.
    kinds.addEventListener('click', event => {
      const link = event.target.closest('a');
      if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (location.href !== link.href) history.pushState(null, '', link.href);
      selectKind();
    });
    window.addEventListener('popstate', selectKind);
    selectKind();
  }
  group?.addEventListener('change', filter);
  input.addEventListener('input', filter);
  filter();
}

function drawSession(bank, topic, lastShown) {
  const eligible = topic ? bank.filter(row => row.topicSlug === topic) : bank;
  const buckets = new Map();
  for (const row of shuffle(eligible)) {
    if (!buckets.has(row.topicSlug)) buckets.set(row.topicSlug, []);
    buckets.get(row.topicSlug).push(row);
  }
  // Draw through all selected topics before returning to any one subject.
  // Unseen questions go first, then those seen least recently in this visit.
  for (const rows of buckets.values()) {
    rows.sort((a, b) => (lastShown.get(b.id) || 0) - (lastShown.get(a.id) || 0));
  }
  const round = [];
  while (buckets.size && round.length < 5) {
    for (const topic of shuffle([...buckets.keys()])) {
      const bucket = buckets.get(topic);
      round.push(bucket.pop());
      if (!bucket.length) buckets.delete(topic);
      if (round.length === 5) break;
    }
  }
  return round;
}

async function setUpQuiz(game) {
  const loading = byId('quiz-loading');
  const select = byId('quiz-topic');
  let bank;
  try {
    bank = await getBank();
    if (!bank.length) throw new Error('Empty fact collection');
  } catch {
    const browse = document.createElement('a');
    browse.href = '/facts/';
    browse.textContent = 'Browse the facts and sources';
    loading.replaceChildren('The questions could not load. ', browse, '.');
    loading.hidden = false;
    return;
  }
  const question = byId('quiz-question'), options = byId('quiz-options');
  const reveal = byId('quiz-reveal'), next = byId('quiz-next');
  const summary = byId('quiz-summary'), again = byId('quiz-again');
  let set, answers, choices;
  const lastShown = new Map();
  let sequence = 0;
  const focus = el => { el.focus(); };
  const score = () => answers.reduce((n, value, i) => n + Number(value === set[i].answer), 0);

  function displayQuestion() {
    const row = set[answers.length];
    lastShown.set(row.id, ++sequence);
    game.dataset.state = 'choose';
    byId('quiz-round').textContent = 'Question ' + (answers.length + 1) + ' of ' + set.length;
    byId('quiz-score').textContent = score() + ' correct';
    question.hidden = false;
    question.textContent = row.question;
    options.hidden = false;
    reveal.hidden = true;
    next.hidden = true;
    summary.hidden = true;
    again.hidden = true;
    choices = shuffle(row.options);
    options.replaceChildren(...choices.map((choice, i) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'quiz-choice';
      button.textContent = choice;
      button.setAttribute('aria-keyshortcuts', String(i + 1));
      button.addEventListener('click', event => answer(choice, event.detail === 0));
      return button;
    }));
  }

  function answer(choice, keyboard) {
    if (game.dataset.state !== 'choose') return;
    game.dataset.state = 'answer';
    const row = set[answers.length];
    answers.push(choice);
    Array.from(options.children).forEach((button, i) => {
      button.disabled = true;
      if (choices[i] === row.answer) button.dataset.result = 'correct';
      else if (choices[i] === choice) button.dataset.result = 'incorrect';
    });
    reveal.hidden = false;
    byId('quiz-feedback').textContent = choice === row.answer
      ? 'Correct! ' + row.answer + '.' : 'The answer is ' + row.answer + '.';
    byId('quiz-fact').textContent = row.fact;
    byId('quiz-method').textContent = row.method;
    byId('quiz-proof').href = row.permalink;
    byId('quiz-record').href = row.record;
    byId('quiz-record').textContent = row.toolName ? 'Open in ' + row.toolName : 'CoolCode record';
    byId('quiz-source').href = row.source;
    byId('quiz-source').textContent = row.publisher;
    byId('quiz-score').textContent = score() + ' correct';
    next.textContent = answers.length === set.length ? 'See my results' : 'Next question';
    next.hidden = false;
    if (keyboard) focus(next);
  }

  function start(moveFocus) {
    set = drawSession(bank, select.value, lastShown);
    answers = [];
    displayQuestion();
    if (moveFocus) focus(question);
  }

  function results() {
    game.dataset.state = 'complete';
    byId('quiz-round').textContent = 'Quiz complete';
    question.hidden = true;
    options.hidden = true;
    reveal.hidden = true;
    next.hidden = true;
    const heading = document.createElement('h2');
    heading.textContent = 'You got ' + score() + ' of ' + set.length + ' right.';
    const history = document.createElement('ol');
    for (const [i, row] of set.entries()) {
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = row.permalink;
      link.textContent = row.title;
      item.append(answers[i] === row.answer ? 'Correct · ' : 'Missed · ', link);
      history.append(item);
    }
    summary.replaceChildren(heading, history);
    summary.hidden = false;
    again.hidden = false;
    focus(summary);
  }

  select.addEventListener('change', () => {
    const url = new URL(location.href);
    if (select.value) url.searchParams.set('topic', select.value);
    else url.searchParams.delete('topic');
    history.replaceState(null, '', url);
    start(false);
  });
  next.addEventListener('click', () => {
    if (game.dataset.state !== 'answer') return;
    if (answers.length === set.length) results();
    else { displayQuestion(); focus(question); }
  });
  again.addEventListener('click', () => start(true));
  document.addEventListener('keydown', event => {
    if (event.repeat || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.target.closest('select,input,textarea,[contenteditable]')) return;
    if (game.dataset.state === 'choose' && /^[1-4]$/.test(event.key)) {
      event.preventDefault();
      answer(choices[Number(event.key) - 1], true);
    }
  });
  const requested = new URLSearchParams(location.search).get('topic');
  if (requested && bank.some(row => row.topicSlug === requested)) select.value = requested;
  loading.hidden = true;
  game.hidden = false;
  start(false);
}

const feature = byId('fact-feature'), search = document.querySelector('[data-fact-search]'), game = byId('quiz-game');
if (feature) setUpFeature(feature);
if (byId('library-search')) setUpLibrarySearch(byId('library-search'));
if (search) setUpSearch(search);
if (game) setUpQuiz(game);
