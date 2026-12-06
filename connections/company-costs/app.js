(() => {
 const root=document.querySelector('#cost-quiz');
 const cards=[...root.querySelectorAll('article')],score=root.querySelector('#score');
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
  details.before(choices,result);
 }
 if(location.hash)document.getElementById(location.hash.slice(1))?.scrollIntoView();
})();
