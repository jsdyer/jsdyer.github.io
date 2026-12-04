// The paper version and the no-script version include every stop and answer.
for (const route of document.querySelectorAll('.route')) {
  const steps = [...route.querySelectorAll('.stop')];
  const back = route.querySelector('.back');
  const next = route.querySelector('.next');
  let index = 0;
  function show(i, focus = true) {
    index = i;
    steps.forEach((item, j) => item.classList.toggle('folded', i !== j));
    back.disabled = i === 0;
    next.textContent = i === steps.length - 1 ? 'Start over ↺' : 'Next stop →';
    if (focus) steps[i].querySelector('h3').focus();
  }
  back.onclick = () => show(Math.max(0, index - 1));
  next.onclick = () => show((index + 1) % steps.length);
  show(0, false);
  route.querySelector('.stepper').hidden = false;
}

for (const card of document.querySelectorAll('.oddity')) {
  const heading = card.querySelector('h3');
  const answer = card.querySelector('.answer');
  const toggle = document.createElement('button');
  toggle.className = 'turn';
  toggle.type = 'button';
  toggle.textContent = heading.textContent;
  toggle.setAttribute('aria-controls', answer.id);
  toggle.setAttribute('aria-expanded', 'false');
  answer.classList.add('folded');
  toggle.onclick = () => toggle.setAttribute('aria-expanded', String(!answer.classList.toggle('folded')));
  const paper = document.createElement('span');
  paper.className = 'folded';
  paper.textContent = heading.textContent;
  heading.replaceChildren(paper, toggle);
}

const box = document.querySelector('#surprise');
const shuffle = document.querySelector('#shuffle');
const pick = document.querySelector('#pick');
const fallback = [...document.querySelectorAll('.stop,.oddity')].map(item => ({
  topic: item.querySelector('.label').textContent.split(' · ').pop(),
  fact: item.querySelector('.finding,.answer p').textContent,
  tool: item.querySelector('.record').textContent.slice(5),
  record: item.querySelector('.record').href,
  proof: item.querySelector('.evidence').href
}));
let request, remaining = [];
async function draw() {
  if (shuffle.disabled) return;
  shuffle.disabled = true;
  try {
    if (!remaining.length) {
      request ??= fetch(box.dataset.draw).then(response => {
        if (!response.ok) throw new Error();
        return response.json();
      }).catch(() => {
        document.querySelector('#pool').textContent = 'The full collection is unavailable. Drawing from the stories on this page.';
        return fallback;
      });
      remaining = [...await request];
    }
    const topic = pick.querySelector('.label');
    const fresh = remaining.filter(row => row.topic !== topic.textContent);
    const choices = fresh.length ? fresh : remaining;
    const row = choices[Math.floor(Math.random() * choices.length)];
    remaining.splice(remaining.indexOf(row), 1);
    topic.textContent = row.topic;
    pick.querySelector('.finding').textContent = row.fact;
    pick.querySelector('.record').textContent = 'Open ' + row.tool;
    pick.querySelector('.record').href = row.record;
    pick.querySelector('.evidence').href = row.proof;
    shuffle.textContent = 'Another surprise →';
  } finally {
    shuffle.disabled = false;
  }
}
shuffle.hidden = false;
shuffle.onclick = draw;
function surpriseLink() {
  if (location.hash === '#surprise') draw();
}
window.addEventListener('hashchange', surpriseLink);
surpriseLink();
