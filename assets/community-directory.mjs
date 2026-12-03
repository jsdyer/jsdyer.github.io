const input = document.querySelector('#directory-search');
const clear = document.querySelector('#clear-search');
const status = document.querySelector('#directory-status');
const noResults = document.querySelector('#no-results');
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
}

function revealAnchor() {
  const target = document.getElementById(location.hash.slice(1));
  if (target?.closest('.subject') && target.closest('[hidden]')) {
    input.value = '';
    filter();
    target.scrollIntoView();
  }
}

input.addEventListener('input', filter);
clear.addEventListener('click', () => {
  input.value = '';
  filter();
  input.focus();
});
window.addEventListener('hashchange', revealAnchor);
window.addEventListener('pageshow', () => { filter(); revealAnchor(); });
if (window.matchMedia('(max-width: 43rem)').matches) subjects.open = false;
input.closest('[role="search"]').hidden = false;
filter();
revealAnchor();
