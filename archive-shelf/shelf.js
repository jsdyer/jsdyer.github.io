'use strict';

const byId = id => document.getElementById(id);
const form = byId('search-form');
const query = byId('query');
const collection = byId('collection');
const issue = byId('issue');
const subject = byId('subject');
for (const label of [...new Set(archiveIssues.flatMap(r => r.subjects || []))].sort()) {
  subject.add(new Option(label, label));
}
function scopeIssues() {
  const selected = issue.value;
  issue.replaceChildren(new Option('All issues', ''));
  for (const record of archiveIssues) {
    if (!subject.value || record.subjects?.includes(subject.value)) {
      issue.add(new Option(record.label + ' · ' + record.topic, record.date));
    }
  }
  issue.value = [...issue.options].some(o => o.value === selected) ? selected : '';
}
const skipCatalogue = byId('skip-catalogue');
const results = byId('results');
const pageSize = 12;
const byteLimit = 12 * 1024 * 1024;
const publicPages = archiveIssues.flatMap(record => {

  return record.pages.map((body, index) => ({
    title: 'The Daily · ' + record.label,
    date: record.date,
    key: record.date + '.' + (index + 1), subjects: record.subjects || [], topic: record.topic,
    number: index + 1,
    body,
    article: body.replace(/Statistics Canada\s*[-–—]\s*Cat\.\s*no\.\s*11-001[-A-Z]*/gi, ' '),
    pdf: record.file + '#page=' + (index + 1),
    original: record.original
  }));
});
const pageByKey = new Map(publicPages.map(p => [p.key,p]));
let pair = [];
let localPages = [];
let localFiles = 0;
let localBytes = 0;
let importGeneration = 0;
let hits = [];
let displayed = 0;
let term = '';
let pattern = null;

function phrasePattern(value) {
  const words = value.match(/[\p{L}\p{N}]+/gu);
  if (!words) return null;
  return new RegExp('(?<![\\p{L}\\p{N}])' + words.join('[^\\p{L}\\p{N}]+') + '(?![\\p{L}\\p{N}])', 'iu');
}

function el(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function excerpt(body, match) {
  if (!match) return ['', '', body.slice(0, 220).trimEnd() + (body.length > 220 ? '…' : '')];
  const start = Math.max(0, match.index - 80);
  const end = Math.min(body.length, match.index + match[0].length + 115);
  const before = body.slice(start, match.index);
  const after = body.slice(match.index + match[0].length, end);
  return [
    start ? '…' + before.replace(/^\S*\s/, '') : before,
    match[0],
    end < body.length ? after.replace(/\s\S*$/, '') + '…' : after
  ];
}

function searchableText(page) {
  return page.pdf && skipCatalogue.checked ? page.article : page.body;
}

function transcript(page) {
  const box = el('p', undefined, 'transcript');
  const text = page.body || 'This page has no text.';
  if (!pattern) { box.textContent = text; return box; }
  let offset = 0, marked = 0;
  for (const match of text.matchAll(new RegExp(pattern.source,'giu'))) {
    box.append(text.slice(offset,match.index),el('mark',match[0]));
    offset = match.index + match[0].length;
    if (++marked >= 500) break;
  }
  box.append(text.slice(offset));
  return box;
}

function showPair() {
  const active = collection.value === 'public' && pair.length === 2;
  byId('reader').hidden = !active;
  byId('open-pair').hidden = active || collection.value !== 'public';
  const target = byId('pair');
  target.replaceChildren();
  if (!active) return;
  for (const [index,key] of pair.entries()) {
    const page = pageByKey.get(key);
    const side = index ? 'Second' : 'First';
    const card = el('article');
    const editions = el('select');
    editions.setAttribute('aria-label',side+' issue');
    for (const r of archiveIssues) editions.add(new Option(r.label+' · '+r.topic,r.date));
    editions.value = page.date;
    const pages = el('select');
    pages.setAttribute('aria-label',side+' page');
    for (const p of publicPages.filter(p => p.date === page.date)) pages.add(new Option('Page '+p.number,p.key));
    pages.value = key;
    const change = (next,control) => {
      pair[index] = next;
      showPair();
      updateAddress();
      target.children[index].querySelectorAll('select')[control].focus();
    };
    editions.onchange = () => change(editions.value+'.1',0);
    pages.onchange = () => change(pages.value,1);
    const link = el('a','Open original PDF · page '+page.number);
    link.href = page.pdf;
    const text = transcript(page);
    text.tabIndex = 0;
    text.setAttribute('aria-label',side+' transcript');
    card.append(el('h4',side+' issue and page'),editions,pages,el('p',page.topic),link,text);
    target.append(card);
  }
  const url = new URL(location.pathname,location.origin);
  url.searchParams.set('pair',pair.join(','));
  if (term) url.searchParams.set('q',term);
  url.hash = 'reader';
  byId('pair-link').href = url;
}

function compare(keys) {
  pair = keys;
  render();
  updateAddress();
  byId('reader-title').focus();
}

function distribution(local) {
  const box = byId('distribution');
  box.replaceChildren();
  if (local || !term || issue.value || !hits.length) return;
  const groups = new Map();
  for (const page of hits) groups.set(page.date,(groups.get(page.date)||0)+1);
  const max = Math.max(...groups.values());
  const details = el('details');
  details.append(el('summary','Matching pages by issue ('+groups.size+')'));
  details.append(el('p','Choose a date to narrow the search. Longer issues have more pages. These selected dates cannot establish a trend.'));
  for (const [date,count] of groups) {
    const button = el('button',undefined,'issue-bar');
    button.type='button';
    const bar=el('span');
    bar.style.width=(100*count/max)+'%';
    button.append(el('span',date),bar,el('strong',String(count)));
    button.onclick=()=>{issue.value=date;search(term);issue.focus();};
    details.append(button);
  }
  box.append(details);
}

function rowFor(page) {
  const row = el('li');
  const body = el('div');
  const heading = el('h4');
  if (page.pdf) {
    const link = el('a', page.title);
    link.href = page.pdf;
    link.setAttribute('aria-label', page.title + ', page ' + page.number + ' (PDF)');
    heading.append(link);
  } else {
    heading.textContent = page.title;
  }
  const passage = el('p');
  const text = searchableText(page);
  const [before, match, after] = excerpt(text, pattern && pattern.exec(text));
  passage.append(before);
  if (match) passage.append(el('mark', match));
  passage.append(after);
  body.append(heading, passage);
  const details = el('details');
  details.append(el('summary', 'Read page text'));
  details.addEventListener('toggle', () => {
    if (details.open && !details.querySelector('.transcript')) {
      details.append(transcript(page));
    }
  });
  body.append(details);
  if (page.pdf) {
    const actions=el('div',undefined,'actions');
    const original=el('a','Government PDF');
    original.href=page.original+'#page='+page.number;
    actions.append(original);
    for (const [index,label] of ['Use as first page','Use as second page'].entries()) {
      const button=el('button',label,'reset');
      button.type='button';
      button.onclick=()=>{
        const next=pair.length ? [...pair] : [page.key, (hits.find(p=>p.key!==page.key)||page).key];
        if (!pair.length && index===1) next.reverse();
        next[index]=page.key;
        compare(next);
      };
      actions.append(button);
    }
    body.append(actions);
  }
  row.append(el('span', 'Page ' + page.number, 'folio'), body);
  return row;
}

function showMore() {
  const next = hits.slice(displayed, displayed + pageSize);
  results.append(...next.map(rowFor));
  displayed += next.length;
  byId('more').hidden = displayed >= hits.length;
}

function render() {
  const local = collection.value === 'local';
  term = query.value.trim().slice(0, 200);
  pattern = phrasePattern(term);
  const browse = !local && !term && !issue.value && !subject.value;
  byId('issue-filter').hidden = local;
  byId('topic-filter').hidden = local;
  byId('discover').hidden = !browse || pair.length > 0;
  showPair();
  byId('catalogue-option').hidden = local;
  byId('import-panel').hidden = !local;
  byId('examples').hidden = local;
  byId('issues').hidden = !browse;
  byId('result-panel').hidden = browse;
  byId('clear').hidden = !term;
  const pages = local ? localPages : publicPages;
  const scope = pages.filter(page => local || ((!subject.value || page.subjects.includes(subject.value)) && (!issue.value || page.date === issue.value)));
  hits = scope.filter(page => !term || (pattern && pattern.test(searchableText(page))));
  distribution(local);
  const footerOnly = !local && pattern ? scope.filter(page => pattern.test(page.body) && !pattern.test(page.article)).length : 0;
  const note = byId('scope-note');
  note.textContent = '';
  if (!term && subject.value && !issue.value) {
    note.textContent = 'Showing every page from issues selected for this topic. A page can cover other releases.';
  }
  if (term) {
    note.append('Searched ' + scope.length + ' pages in ' + (local ? 'your files.' : issue.value ? 'this issue of The Daily.' : new Set(scope.map(p=>p.date)).size + ' selected issues of The Daily.'));
    if (footerOnly) {
      note.append(' ' + footerOnly + (footerOnly === 1 ? ' page matches' : ' pages match') + ' only in the printed catalogue label. ');
      const toggle = el('button', skipCatalogue.checked ? 'Include catalogue labels' : 'Hide catalogue labels', 'reset');
      toggle.type = 'button';
      toggle.addEventListener('click', () => {
        skipCatalogue.checked = !skipCatalogue.checked;
        search(query.value);
        skipCatalogue.focus();
      });
      note.append(toggle);
    }
  }
  results.replaceChildren();
  displayed = 0;
  const count = hits.length + (hits.length === 1 ? ' page' : ' pages');
  byId('summary').textContent = term ? count + ' matching “' + term + '”' : count;
  byId('export').hidden = !hits.length;
  byId('more').hidden = true;
  if (browse) return;
  if (hits.length) {
    showMore();
  } else {
    const hint = term && !pattern ? 'Enter at least one letter or number.'
      : local && !localPages.length ? 'Choose files above to search this tab’s collection.'
      : local ? 'Try another word or add a file that contains this phrase.'
      : issue.value || subject.value ? 'This search is limited by the selected issue or topic.'
      : 'Try broadband or dial-up, or choose Browse originals.';
    const message = el('li', hint, 'empty');
    if (!local && pattern && (subject.value || issue.value)) {
      const matches = publicPages.filter(page => pattern.test(searchableText(page))).length;
      if (matches) {
        const expand = el('button', 'Show ' + matches + (matches === 1 ? ' matching page' : ' matching pages') + ' across all issues', 'reset');
        expand.type = 'button';
        expand.addEventListener('click', () => {
          subject.value = '';
          scopeIssues();
          issue.value = '';
          search(term);
          byId('summary').focus();
        });
        message.append(' ', expand);
      } else {
        message.append(' No matches in the other selected editions either. This collection covers only ' + archiveIssues.length + ' issues of The Daily.');
      }
    } else if (!local && pattern && !footerOnly) {
      message.append(' This collection covers only ' + archiveIssues.length + ' issues of The Daily.');
    }
    results.append(message);
  }
}

function updateAddress() {
  const url = new URL(location.href);
  const isPublic = collection.value === 'public';
  for (const [name, value] of [['q', term], ['topic',subject.value], ['pair',pair.join(',')], ['issue', issue.value], ['body', skipCatalogue.checked ? '1' : '']]) {
    if (isPublic && value) url.searchParams.set(name, value);
    else url.searchParams.delete(name);
  }
  if ((url.hash === '#issues' && byId('issues').hidden) || (!pair.length && url.hash === '#reader') || (!isPublic && url.hash)) url.hash='';
  if (url.href !== location.href) history.pushState(null, '', url);
}

function search(value) {
  query.value = value.trim().slice(0, 200);
  render();
  updateAddress();
}

function readAddress() {
  const params = new URLSearchParams(location.search);
  collection.value = 'public';
  skipCatalogue.checked = params.get('body') === '1';
  subject.value = [...subject.options].some(o=>o.value===params.get('topic')) ? params.get('topic') : '';
  scopeIssues();
  const keys=(params.get('pair')||'').split(',');
  pair=keys.length===2 && keys.every(k=>pageByKey.has(k)) ? keys : [];
  const date = params.get('issue');
  issue.value = [...issue.options].some(o=>o.value===date) ? date : '';
  query.value = (params.get('q') || '').trim().slice(0, 200);
  render();
}

form.addEventListener('submit', event => {
  event.preventDefault();
  search(query.value);
});
for (const button of form.querySelectorAll('[data-term]')) {
  button.addEventListener('click', () => search(button.dataset.term));
}
byId('clear').addEventListener('click', () => {
  search('');
  query.focus();
});
// Enhance the static PDF list so the originals remain available without JavaScript.
const year = byId('year');
const originals = [...document.querySelectorAll('.issue-list li')];
function filterYear() {
  let count = 0;
  for (const row of originals) {
    row.hidden = !!year.value && row.dataset.year !== year.value;
    if (!row.hidden) count++;
  }
  byId('issue-count').textContent = count + (count === 1 ? ' issue' : ' issues');
}
function openOriginal(date) {
  collection.value = 'public';
  subject.value = '';
  scopeIssues();
  pair = [];
  issue.value = date;
  search('');
}
for (const row of originals) {
  const date = row.querySelector('a').href.match(/the-daily-([0-9-]+)\.pdf$/)[1];
  row.dataset.year = date.slice(0, 4);
  const button = el('button', 'Read pages');
  button.type = 'button';
  button.setAttribute('aria-label', 'Read pages from ' + row.querySelector('strong').textContent);
  button.onclick = () => {
    openOriginal(date);
    byId('summary').focus();
    byId('summary').scrollIntoView({block:'start'});
  };
  row.lastElementChild.prepend(button);
}
for (const y of new Set(originals.map(row => row.dataset.year))) year.add(new Option(y, y));
year.onchange = filterYear;
filterYear();
byId('year-picker').hidden = false;
byId('browse').addEventListener('click', () => {
  year.value = '';
  filterYear();
  openOriginal('');
});
byId('more').addEventListener('click', () => {
  const firstNew = displayed;
  showMore();
  const target = results.children[firstNew]?.querySelector('a, summary');
  if (target) target.focus();
});
byId('open-pair').onclick=()=>compare(hits.length>=2 ? hits.slice(0,2).map(p=>p.key) : ['2001-07-26.2','2003-09-23.5']);
byId('close-pair').onclick=()=>{pair=[];render();updateAddress();byId('open-pair').focus();};
subject.onchange=()=>{issue.value='';scopeIssues();search(query.value);};
collection.addEventListener('change', () => {
  subject.value='';scopeIssues();pair=[];
  issue.value = '';
  search('');
});
issue.addEventListener('change', () => search(query.value));
skipCatalogue.addEventListener('change', () => search(query.value));
byId('files').addEventListener('change', async event => {
  const input = event.target;
  const files = Array.from(input.files);
  if (!files.length) return;
  const generation = importGeneration;
  const errors = [];
  input.disabled = true;
  try {
    for (const file of files) {
      if (generation !== importGeneration) break;
      if (!/\.(txt|md|markdown)$/i.test(file.name)) {
        errors.push(file.name + ' needs to be text or Markdown.');
        continue;
      }
      if (localBytes + file.size > byteLimit) {
        errors.push(file.name + ' exceeds the 12 MiB total for this tab.');
        continue;
      }
      let body;
      try {
        body = new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer());
      } catch {
        errors.push(file.name + ' could not be read as UTF-8.');
        continue;
      }
      if (generation !== importGeneration) break;
      const remainingPages = 2500 - localPages.length;
      const pages = body.split('\f', remainingPages + 1);
      if (pages.length > remainingPages) {
        errors.push(file.name + ' exceeds the 2,500 pages allowed in this tab.');
        continue;
      }
      for (const [index, content] of pages.entries()) {
        localPages.push({title: file.name, number: index + 1, body: content});
      }
      localFiles++;
      localBytes += file.size;
    }
    if (generation === importGeneration) {
      byId('import-status').textContent = localFiles + (localFiles === 1 ? ' file, ' : ' files, ')
        + localPages.length + (localPages.length === 1 ? ' page. ' : ' pages. ') + errors.join(' ');
      byId('forget').hidden = !localFiles;
      render();
    }
  } finally {
    input.value = '';
    input.disabled = false;
  }
});

byId('forget').addEventListener('click', () => {
  importGeneration++;
  localPages = [];
  localFiles = 0;
  localBytes = 0;
  byId('forget').hidden = true;
  byId('import-status').textContent = 'Files removed from this tab.';
  search('');
});

byId('export').addEventListener('click', () => {
  const records = hits.map(page => {
    const text = searchableText(page);
    const record = {document: page.title, page: page.number, excerpt: excerpt(text, pattern && pattern.exec(text)).join('')};
    if (page.pdf) Object.assign(record, {publisher: 'Statistics Canada', issue_date: page.date,
      page_url: new URL(page.pdf, location.href).href, original_pdf: page.original});
    return record;
  });
  const output = {query: term, results: records};
  if (collection.value === 'public') {
    output.topic = subject.value;
    output.issue = issue.value;
    output.include_catalogue_labels = !skipCatalogue.checked;
    output.attribution = 'Adapted from Statistics Canada, The Daily, issue dates cited in each result. This does not constitute an endorsement by Statistics Canada of this product.';
    output.licence = 'https://www.statcan.gc.ca/en/terms-conditions/open-licence';
  }
  const file = new Blob([JSON.stringify(output, null, 2) + '\n'], {type: 'application/json'});
  const url = URL.createObjectURL(file);
  const download = el('a');
  download.href = url;
  download.download = 'archive-shelf-results.json';
  download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

window.addEventListener('popstate', readAddress);
readAddress();
form.hidden = false;
