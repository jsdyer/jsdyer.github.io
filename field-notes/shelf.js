(() => {
  const shelf=document.getElementById('note-finder');
  const q=s=>shelf.querySelector(s);
  const search=q('input'),printables=q('[type=checkbox]'),surprise=q('[data-spin]');
  const fold=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  const sheets=new Map([...document.querySelectorAll('#activities a[download]')].map(a=>[new URL('.',a.href).pathname,a]));
  const cards=[...document.querySelectorAll('article.entry')].map(el=>{
    const link=el.querySelector('h2 a');
    const pdf=sheets.get(link.pathname);
    if(pdf){
      const a=pdf.cloneNode(false);
      a.className='note-sheet';a.textContent='Activity PDF ↓';
      a.setAttribute('aria-label','Activity PDF for '+link.textContent);
      el.querySelector('.entry-meta').append(a);
    }
    return {el,link,pdf,key:fold(el.textContent+' '+link.pathname.split('/').at(-2))};
  });
  let visible,previous;
  function filter(save=true){
    const terms=fold(search.value).split(' ');
    visible=cards.filter(({el,pdf,key})=>{
      el.hidden=!!((printables.checked&&!pdf)||terms.some(t=>!key.includes(t)));
      return !el.hidden;
    });
    surprise.disabled=!visible.length;
    q('output').textContent=visible.length?visible.length+' of '+cards.length+' stories':'No matches. Try a shorter phrase or clear the filters.';
    for(const btn of shelf.querySelectorAll('[data-topic]'))btn.setAttribute('aria-pressed',String(fold(btn.textContent)===fold(search.value)));
    if(save){
      const url=new URL(location.href);
      for(const [key,value] of [['find',search.value.trim()],['sheets',printables.checked?'1':'']]){
        if(value)url.searchParams.set(key,value);else url.searchParams.delete(key);
      }
      history.replaceState(null,'',url);
    }
  }
  function restore(){
    const params=new URLSearchParams(location.search);
    search.value=params.get('find')||'';
    printables.checked=params.get('sheets')==='1';
    filter(false);
  }
  search.oninput=printables.onchange=()=>filter();
  q('[data-clear]').onclick=()=>{search.value='';printables.checked=false;filter();search.focus();};
  for(const btn of shelf.querySelectorAll('[data-topic]'))btn.onclick=()=>{
    search.value=btn.getAttribute('aria-pressed')==='true'?'':btn.textContent;filter();
  };
  surprise.onclick=()=>{
    const pool=visible.length>1?visible.filter(c=>c!==previous):visible;
    previous=pool[Math.floor(Math.random()*pool.length)];
    previous.link.focus({preventScroll:true});
    previous.el.scrollIntoView({block:'center'});
  };
  restore();shelf.hidden=false;
  window.addEventListener('pageshow',restore);
})();
