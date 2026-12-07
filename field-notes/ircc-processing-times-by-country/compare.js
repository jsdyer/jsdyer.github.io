(async () => {
  const picker=document.querySelector('#picker'), select=document.querySelector('#place');
  const query=document.querySelector('#filter'), label=document.querySelector('#chosen');
  const body=document.querySelector('#editions'), status=document.querySelector('#result');
  const count=document.querySelector('#matches');
  const clean=s=>s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().trim();
  try {
    const response=await fetch('/facts/inputs/processing-times-2026-12-02.json');
    if(!response.ok)throw Error();
    const {places,programs}=await response.json();
    const list=Object.entries(places).sort((a,b)=>a[1].name.localeCompare(b[1].name,'en'));
    function show(code) {
      const place=places[code];
      label.textContent=place.name;
      const rows=Object.entries(programs).map(([key,name])=>{
        const [a,b]=place.values[key],unit=['study','work'].includes(key)?'week':'day';
        const format=n=>n===null?'—':n+' '+unit+(n===1?'':'s');
        const change=a===null||b===null?'—':a===b?'Same':format(Math.abs(b-a))+(b>a?' longer':' shorter');
        const tr=document.createElement('tr'), th=document.createElement('th'), link=document.createElement('a');
        th.scope='row';
        link.textContent=name;
        link.href='/processinghistory/?'+new URLSearchParams({program:key,country:code,baseline:'2026-11-04'});
        th.append(link);tr.append(th);
        for(const value of [format(a),format(b),change])tr.insertCell().textContent=value;
        tr.lastChild.dataset.direction=a===null||b===null?'':Math.sign(b-a);
        return tr;
      });
      body.replaceChildren(...rows);
      status.textContent='Showing '+place.name+'.';
    }
    function filter(preferred) {
      const q=clean(query.value);
      const matches=list.filter(([code,p])=>clean(p.name+' '+code).includes(q));
      const exact=matches.find(([code,p])=>clean(code)===q||clean(p.name)===q);
      const chosen=preferred||exact?.[0]||matches[0]?.[0];
      select.replaceChildren(...matches.map(([code,p])=>new Option(p.name,code)));
      select.disabled=!matches.length;
      count.textContent=matches.length?matches.length+(matches.length===1?' match':' matches'):'No match. Clear the search or try a shorter name.';
      document.querySelector('#comparison').hidden=!matches.length;
      if(chosen){select.value=chosen;show(chosen);}
      else status.textContent='';
    }
    query.addEventListener('input',()=>filter());
    select.addEventListener('change',()=>show(select.value));
    for(const button of picker.querySelectorAll('button'))button.onclick=()=>{query.value='';filter(button.dataset.code);};
    query.value='';
    filter('IN');
    picker.hidden=false;
  } catch {
    count.textContent='The country selector could not load. The India example and the downloadable figures are available below.';
  }
})();
