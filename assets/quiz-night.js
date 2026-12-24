// Enhance the four printable questions. A reload starts with a clean score.
(() => {
  const rounds = Array.from(document.querySelectorAll('#game .round'));
  if (!rounds.length) return;
  const $ = id => document.getElementById(id);
  const advance = $('advance');
  const score = document.querySelector('.score');
  const result = $('result');
  let index = 0;
  let tally = 0;
  const reveal = (round, chosen) => {
    if (round !== rounds[index] || round.hasAttribute('data-played')) return;
    const correct = Number(round.dataset.answer);
    const buttons = [...round.querySelectorAll('button')];
    const right = correct === chosen;
    if (right) tally++;
    buttons.forEach((button,i)=>{
      button.disabled = true;
      if (i===correct) button.className = 'right';
      else if (i===chosen) button.className = 'miss';
    });
    round.dataset.played = right ? 'Correct' : 'Missed';
    round.querySelector('details').open = true;
    const title = round.querySelector('.reveal strong');
    title.textContent = (right ? '✓ Correct · ' : 'Answer · ') + buttons[correct].textContent;
    $('tally').textContent = tally + ' correct';
    advance.textContent = index + 1 === rounds.length ? 'See my score →' : 'Next question →';
    advance.hidden = false;
    title.tabIndex = -1;
    title.focus({preventScroll:true});
    advance.scrollIntoView({block:'nearest'});
  };
  function show(focus) {
    result.hidden = true;
    advance.hidden = true;
    rounds.forEach((r,i)=>{r.hidden=i!==index;});
    $('progress').textContent = 'Question ' + (index+1) + ' of ' + rounds.length;
    $('tally').textContent = tally + ' correct';
    if (focus) {
      rounds[index].querySelector('h2').focus({preventScroll:true});
      score.scrollIntoView({block:'start'});
    }
  }
  function finish() {
    rounds.forEach(r=>{r.hidden=true;});
    const links = result.querySelector('ul');
    links.replaceChildren();
    for (const r of rounds) {
      const row = document.createElement('li');
      const label = document.createElement('span');
      label.textContent = r.dataset.played;
      row.append(label,r.querySelector('.explore').cloneNode(true));
      links.append(row);
    }
    $('progress').textContent = 'All questions answered';
    result.hidden = false;
    const heading = result.querySelector('h2');
    heading.textContent = tally + ' out of ' + rounds.length + (tally===rounds.length ? ' · Perfect round!' : '');
    advance.textContent = 'Play again ↻';
    heading.focus({preventScroll:true});
    score.scrollIntoView({block:'start'});
  }
  rounds.forEach(round=>{
    round.querySelectorAll('li').forEach((option,i)=>{
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = option.textContent;
      button.addEventListener('click',()=>reveal(round,i));
      option.replaceChildren(button);
    });
    round.querySelector('summary').hidden = true;
  });
  advance.addEventListener('click',()=>{
    if (!result.hidden) {
      index=0;
      tally=0;
      $('shared').textContent = '';
      rounds.forEach(round=>{
        delete round.dataset.played;
        round.querySelector('details').open = false;
        round.querySelectorAll('button').forEach(button=>{button.disabled=false;button.className='';});
      });
    } else index++;
    if (index === rounds.length) finish();
    else show(true);
  });
  $('share-quiz').addEventListener('click',async()=>{
    const url = document.querySelector('link[rel="canonical"]').href;
    try {
      await navigator.clipboard.writeText(url);
      $('shared').textContent = "Link copied without your score.";
    } catch {
      $('shared').textContent = url;
    }
  });
  score.hidden=false;
  document.querySelector('#game').classList.add('playing');
  show(false);
})();
