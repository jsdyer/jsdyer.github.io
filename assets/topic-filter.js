// Keep the directory and its links usable offline and without scripting.
const panel = document.querySelector('.topic-filter');
const field = document.getElementById('topic-query');
const status = document.getElementById('topic-total');
const reset = document.getElementById('topic-clear');
const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
const topics = [...document.querySelectorAll('.topic-index .article-body section')].map(section => ({
  section,
  words: normalize([section.querySelector('h2').textContent, section.querySelector('p').textContent, section.dataset.tools].join(' '))
}));
function filter() {
  const terms = normalize(field.value).trim().split(/\s+/);
  let count = 0;
  for (const {section, words} of topics) {
    section.hidden = !terms.every(term => words.includes(term));
    if (!section.hidden) count++;
  }
  status.textContent = count ? count + ' of ' + topics.length + ' guides' : 'No matches. Try a place, a subject or a tool name.';
  reset.disabled = !field.value;
}
field.addEventListener('input', filter);
reset.addEventListener('click', () => {
  field.value = '';
  filter();
  field.focus();
});
window.addEventListener('pageshow', filter);
filter();
panel.hidden = false;
