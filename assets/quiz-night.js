// Keep each set’s progress in this page only. A reload starts with a clean score.
(() => {
  const all = Array.from(document.querySelectorAll('#game .round'));
  if (!all.length) return;
  const sets = [...document.querySelectorAll('#sets button')];
  const games = sets.map((_,i)=>({rounds:all.slice(i*4,i*4+4),index:0,tally:0}));
  let rounds, current;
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
    advance.hidden = !rounds[index].dataset.played;
    advance.textContent = index + 1 === rounds.length ? 'See my score →' : 'Next question →';
    rounds.forEach((r,i)=>{r.hidden=i!==index;});
    $('progress').textContent = 'Question ' + (index+1) + ' of ' + rounds.length;
    $('tally').textContent = tally + ' correct';
    if (focus) {
      rounds[index].querySelector('h2').focus({preventScroll:true});
      score.scrollIntoView({block:'start'});
    }
  }
  function finish(focus=true) {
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
    advance.hidden = false;
    if (focus) {
      heading.focus({preventScroll:true});
      score.scrollIntoView({block:'start'});
    }
  }
  const hash = n => n === 0 ? '' : '#set=' + sets[n].dataset.set;
  const readSet = () => Math.max(0,sets.findIndex((_,i)=>location.hash === hash(i)));
  const nextSet = () => (current+1) % sets.length;
  function choose(n,focus=false) {
    if (n === current) return;
    if (rounds) Object.assign(games[current],{index,tally});
    current=n;
    ({rounds,index,tally} = games[current]);
    sets.forEach((button,i)=>button.setAttribute('aria-pressed',String(n===i)));
    $('choose-set').textContent = sets[n].textContent.trim() + ' · Change set ▾';
    $('other-set').textContent = 'Go to set '+(nextSet()+1)+' →';
    $('shared').textContent = '';
    all.forEach(round=>{round.hidden=true;});
    if (index === rounds.length) finish(focus);
    else show(focus);
  }
  function switchSet(n, focus) {
    history.replaceState(null,'',location.pathname+location.search+hash(n));
    choose(n,focus);
  }
  const picker = $('choose-set');
  function toggleSets(open) {
    $('sets').hidden = !open;
    picker.setAttribute('aria-expanded',String(open));
    if (open) sets[current].focus();
  }
  picker.addEventListener('click',()=>toggleSets($('sets').hidden));
  $('sets').addEventListener('keydown',event=>{
    if (event.key === 'Escape') {
      toggleSets(false);
      picker.focus();
    }
  });
  sets.forEach((button,i)=>button.addEventListener('click',()=>{
    toggleSets(false);
    if (i === current) picker.focus();
    else switchSet(i,true);
  }));
  $('other-set').addEventListener('click',()=>{toggleSets(false); switchSet(nextSet(),true);});
  window.addEventListener('hashchange',()=>choose(readSet()));
  all.forEach(round=>{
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
    const url = document.querySelector('link[rel="canonical"]').href + hash(current);
    try {
      await navigator.clipboard.writeText(url);
      $('shared').textContent = "Link copied without your score.";
    } catch {
      $('shared').textContent = url;
    }
  });
  score.hidden=false;
  document.querySelector('#game').classList.add('playing');
  picker.hidden=false;
  choose(readSet());
  // Shared sets can start below a long fact or navigation on a small phone.
  // Keep the invitation and set picker in reach without moving keyboard focus.
  if (readSet() && window.scrollY === 0) requestAnimationFrame(()=>{
    if (window.scrollY === 0 && rounds[index]?.getBoundingClientRect().bottom > innerHeight)
      document.querySelector('.invitation').scrollIntoView({block:'start'});
  });
})();
