const input = document.querySelector('#directory-search');
const clear = document.querySelector('#clear-search');
const status = document.querySelector('#directory-status');
const noResults = document.querySelector('#no-results');
const ideas = Array.from(document.querySelectorAll('.directory-ideas button'));
const subjects = document.querySelector('#directory-subjects');
const groups = Array.from(document.querySelectorAll('.subject'), section => {
  const topic = section.querySelector('h2').textContent;
  const navItem = subjects.querySelector(`a[href="#${section.id}"]`).closest('li');
  const entries = Array.from(section.querySelectorAll('.resource'), element => ({
    element,
    terms: normalize([topic, element.id, ...Array.from(element.querySelectorAll('.resource-source > span, h3, p'), field => field.textContent)].join(' ')),
  }));
  return { section, navItem, entries };
});

function normalize(value) {
  return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
}

function filter() {
  const tokens = normalize(input.value).trim().split(/\s+/).filter(Boolean);
  let matches = 0;
  let topics = 0;
  for (const { section, navItem, entries } of groups) {
    let count = 0;
    for (const { element, terms } of entries) {
      element.hidden = !tokens.every(token => terms.includes(token));
      if (!element.hidden) count += 1;
    }
    section.hidden = navItem.hidden = count === 0;
    navItem.querySelector('.subject-count').textContent = count;
    matches += count;
    if (count) topics += 1;
  }
  status.textContent = `${matches} ${matches === 1 ? 'resource' : 'resources'} across ${topics} ${topics === 1 ? 'subject' : 'subjects'}`;
  clear.hidden = input.value.length === 0;
  noResults.hidden = matches !== 0;
  for (const button of ideas) {
    button.setAttribute('aria-pressed', String(normalize(button.textContent) === normalize(input.value.trim())));
  }
}

// Keep search terms in the fragment so they stay out of server requests.
// Existing subject and listing permalinks still open the full directory.
function updateSearch() {
  filter();
  const url = new URL(location.href);
  const term = input.value.trim();
  url.hash = term ? new URLSearchParams({ q: term }).toString() : '';
  if (url.href !== location.href) history.replaceState(null, '', url);
}

function restoreSearch() {
  const fragment = location.hash.slice(1);
  const target = document.getElementById(fragment);
  const wasFiltered = target?.closest('.subject') && input.value;
  input.value = new URLSearchParams(fragment).get('q') || '';
  filter();
  if (wasFiltered) target.scrollIntoView();
}

for (const button of ideas) {
  button.addEventListener('click', () => {
    input.value = button.getAttribute('aria-pressed') === 'true' ? '' : button.textContent;
    updateSearch();
  });
}
input.addEventListener('input', updateSearch);
clear.addEventListener('click', () => {
  input.value = '';
  updateSearch();
  input.focus();
});
window.addEventListener('hashchange', restoreSearch);
window.addEventListener('pageshow', restoreSearch);
if (window.matchMedia('(max-width: 43rem)').matches) subjects.open = false;
input.closest('[role="search"]').hidden = false;
restoreSearch();

const regionSelect = document.querySelector('#primary-care select');
if (regionSelect) {
  const updateGuide = () => {
    const region = regionSelect.value;
    for (const link of document.querySelectorAll('#primary-care a[data-goal]')) {
      const query = new URLSearchParams({goal: link.dataset.goal});
      if (region) query.set('region', region);
      link.hash = query.toString();
    }
  };
  regionSelect.hidden = false;
  regionSelect.addEventListener('change', updateGuide);
  updateGuide();
}
