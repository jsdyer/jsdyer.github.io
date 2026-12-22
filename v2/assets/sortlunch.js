(() => {
  const root = document.getElementById('dd-sortlunch');
  const $ = selector => root.querySelector(selector);
  const box='<path d="M16 57L92 24 169 49 91 90Z" fill="#f1bf72"/><path d="M16 57L91 90 169 49V61L91 103 16 70Z" fill="#c37f44"/>';
  const cards=[
    ['Clean cardboard pizza lid','blue','Separate it from the greasy part. Flatten dry cardboard.',box,'pizza-box/'],
    ['Greasy cardboard pizza base','green','Remove plastic clips. Tear off any clean sections for recycling.',box+'<path fill="#af5e28" d="M55 54q27-27 65 0t-35 14Z"/><circle cx="102" cy="40" r="7" fill="#bd6234"/>','pizza-box/'],
    ['Wooden chopsticks','grey','Toronto keeps wooden chopsticks out of organics.','<path d="M26 94L151 21 157 31 29 98ZM34 102L168 57 165 47 33 99Z" fill="#b96025" stroke="#673521"/>'],
    ['Empty paper coffee cup','blue','Remove the lid and sleeve. This example is a regular paper beverage cup.','<path fill="#fff" d="M50 27H130L119 103H61Z"/><path fill="#e76641" d="M52 43H128L122 83H58Z"/><ellipse cx="90" cy="27" rx="40" ry="9" fill="#c3ae9c" stroke="white" stroke-width="5"/><circle cx="90" cy="63" r="13" fill="#fff2c7"/>','coffee-cup/'],
    ['Apple core','green','Remove the sticker. The remaining fruit goes with food scraps.','<path fill="#fff2c5" d="M58 29H122Q84 54 121 94H59Q96 54 58 29Z"/><path fill="#c13031" d="M53 34Q56 9 91 23Q120 10 127 34ZM54 83H126Q121 110 90 99Q56 108 54 83Z"/><path stroke="#533a20" stroke-width="5" d="M91 24l6-20"/><ellipse cx="92" cy="54" rx="4" ry="7" fill="#592b18"/>'],
    ['Compostable plastic container','grey','Compostable packaging stays out of both the Green Bin and the Blue Bin.','<path d="M29 45H151L134 100H44Z" fill="#f7fff0" stroke="#678068" stroke-width="2"/><rect x="21" y="34" width="138" height="15" rx="6" fill="#92b483"/><path d="M78 84Q65 56 111 58Q102 92 78 84" fill="#32874a"/>']
  ];
  const bins=[...$('#sb-bins').children],next=$('#sb-next');
  let i=0,score=0;
  function deal(){
    const [name,,,picture,path]=cards[i];
    $('#sb-label').textContent=name;$('#sb-item').innerHTML=picture;
    $('#sb-count').textContent=(i+1)+' of '+cards.length+' · '+score+' right';
    $('#sb-msg').textContent='Choose a bin for this item.';
    const link=$('#sb-link');link.href='https://coolcode.ca/whichbin/'+(path||'');
    link.textContent='See '+(path==='pizza-box/'?'the pizza box':path?'the coffee cup':'more examples')+' in Which Bin';
    bins.forEach(b=>{b.disabled=false;b.removeAttribute('aria-pressed');});
    next.hidden=true;
  }
  for(const b of bins)b.onclick=()=>{
    const [,key,tip]=cards[i],answer=bins.find(el=>el.value===key);
    const ok=b===answer;
    if(ok)score++;
    for(const el of bins)el.disabled=true;
    answer.setAttribute('aria-pressed','true');
    $('#sb-msg').textContent=(ok?'Correct · ':'Answer · ')+answer.textContent+'. '+tip;
    $('#sb-count').textContent=score+' of '+(i+1)+' right';
    next.textContent=i+1===cards.length?'Play again':'Next item →';next.hidden=false;next.focus({preventScroll:true});
  };
  next.onclick=()=>{i=(i+1)%cards.length;if(!i)score=0;deal();bins[0].focus({preventScroll:true});};
  deal();
})();
