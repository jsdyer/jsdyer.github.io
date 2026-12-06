(() => {
 const root=document.querySelector('#cost-quiz');
 const cards=[...root.querySelectorAll('article')],score=root.querySelector('#score');
 const jump=document.createElement('div'),select=document.createElement('select'),label=document.createElement('label');
 jump.className='jump';
 label.textContent='Jump to a question';
 label.htmlFor=select.id='question-list';
 select.add(new Option('Choose a topic',''));
 for(const card of cards){
  select.add(new Option(card.querySelector('small').textContent,card.id));
  card.tabIndex=-1;
 }
 function visit(id){
  const card=document.getElementById(id);
  if(!cards.includes(card))return;
  location.hash=id;
  card.focus({preventScroll:true});
  card.scrollIntoView();
  select.value='';
 }
 select.onchange=()=>visit(select.value);
 const random=document.createElement('button');
 random.type='button';
 random.textContent='Surprise me';
 random.onclick=()=>{
  const remaining=cards.filter(c=>!c.dataset.done);
  const pool=remaining.length?remaining:cards;
  visit(pool[Math.floor(Math.random()*pool.length)].id);
 };
 jump.append(label,select,random);
 score.before(jump);
 let answered=0,correct=0;
 for(const card of cards){
  const details=card.querySelector('details'), choices=document.createElement('div'),result=document.createElement('p');
  choices.className='choices';
  choices.setAttribute('role','group');
  choices.setAttribute('aria-label',card.querySelector('h2').textContent);
  result.setAttribute('role','status');
  const labels=card.dataset.options.split('|'),answer=Number(card.dataset.answer);
  for(const [i,label] of labels.entries()){
   const button=document.createElement('button');
   button.type='button';button.textContent=label;
   button.onclick=()=>{
    if(card.dataset.done)return;
    card.dataset.done='yes';
    answered++;correct+=Number(i===answer);
    for(const [j,b] of [...choices.children].entries()){
     b.setAttribute('aria-disabled','true');
     if(j===answer)b.classList.add('right');
    }
    result.textContent=(i===answer?'Correct. ':'You chose '+label+'. The answer is '+labels[answer]+'. ')+correct+' correct out of '+answered+' answered.';
    details.open=true;
    score.hidden=false;
    score.textContent=answered+' of '+cards.length+' answered · '+correct+' correct. Reload to play again.';
   };
   choices.append(button);
  }
  const next=document.createElement('button');
  next.type='button';
  next.textContent='Try another question';
  next.hidden=true;
  next.onclick=()=>random.click();
  choices.addEventListener('click',()=>{next.hidden=false});
  const permalink=document.createElement('a');
  permalink.href='#'+card.id;
  permalink.textContent='Link to this question';
  details.before(choices,result);
  details.after(next,permalink);
 }
 if(location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView();
})();
