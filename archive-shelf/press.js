// This view only uses the public Statistics Canada issues. It never sees local imports.
(() => {
  const panel=byId('press');
  const first=byId('phrase-a'),second=byId('phrase-b'),select=byId('press-date');
  const numbers=byId('press-count'),answer=byId('press-answer'),strip=byId('press-strip');
  const books=archiveIssues.map(record=>({
    record, pages:publicPages.filter(page=>page.date===record.date)
  })).sort((a,b)=>a.record.date.localeCompare(b.record.date));
  for(const {record} of books)select.add(new Option(record.label,record.date));
  let matches;
  function open(date){
    select.value=date;
    const index=select.selectedIndex;
    const {record,pages}=books[index];
    [...strip.children].forEach((b,i)=>{
      b.setAttribute('aria-pressed',String(i===index));
      b.tabIndex=i===index?0:-1;
    });
    answer.replaceChildren(el('b',record.topic));
    const pair=[];
    for(const [n,list] of matches[index].entries()){
      const text=[first,second][n].value.trim();
      const line=el('p',text+' · '+list.length+' of '+pages.length+' pages');
      if(list.length){
        const page=list[0];
        const link=el('a','PDF p. '+page.number);
        link.href=page.pdf;
        line.append(' ',link);
        pair.push(list.find(p=>p.key!==pair[0]?.key)||page);
      }
      answer.append(line);
    }
    const original=el('a','Original issue');
    original.href=record.original;
    if(pair.length===2){
      if(pair[0].key!==pair[1].key){
        const a=el('a','Read both pages together →');
        a.href='?pair='+pair.map(page=>page.key).join(',')+'#reader';
        answer.append(a,' · ');
      }else answer.append(el('p','Both phrases occur on page '+pair[0].number+'.'));
    }
    answer.append(original);
  }
  function compareWords(){
    const patterns=[first,second].map(input=>phrasePattern(input.value));
    strip.replaceChildren();
    select.disabled=patterns.includes(null);
    byId('press-both').disabled=true;
    if(select.disabled){
      numbers.textContent='Enter a word or phrase in each box.';
      answer.replaceChildren();
      return;
    }
    matches=books.map(({pages})=>patterns.map(re=>pages.filter(p=>re.test(p.article))));
    const any=matches.findIndex(pair=>pair.some(a=>a.length));
    const both=matches.findIndex(pair=>pair.every(a=>a.length));
    for(const [i,pair] of matches.entries()){
      const b=el('button');
      b.type='button';
      const desc=books[i].record.label+' · '+pair[0].length+' pages for the first phrase, '+pair[1].length+' for the second';
      b.title=desc;
      b.setAttribute('aria-label',desc);
      for(const hits of pair){
        const mark=el('i');
        if(hits.length)mark.className='ink';
        b.append(mark);
      }
      b.onclick=()=>open(books[i].record.date);
      b.onkeydown=e=>{
        const d={ArrowLeft:-1,ArrowRight:1}[e.key];
        if(!d)return;
        e.preventDefault();
        const j=(i+d+books.length)%books.length;
        open(books[j].record.date);
        strip.children[j].focus();
      };
      strip.append(b);
    }
    numbers.textContent=matches.filter(p=>p.every(a=>a.length)).length+' of '+books.length+' issues mention both.';
    byId('press-both').disabled=both<0;
    byId('press-both').onclick=()=>open(books[both].record.date);
    open(books[both>=0?both:Math.max(0,any)].record.date);
  }
  select.onchange=()=>open(select.value);
  panel.querySelector('form').onsubmit=e=>{e.preventDefault();compareWords();};
  for(const input of [first,second])input.oninput=compareWords;
  for(const button of panel.querySelectorAll('[data-phrases]'))button.onclick=()=>{
    [first.value,second.value]=button.dataset.phrases.split('|');
    compareWords();
  };
  compareWords();
  panel.hidden=false;
})();
