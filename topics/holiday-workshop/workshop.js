(() => {
  const {upcoming,countdown} = window.CoolCodeHolidays;
  const $ = id => document.getElementById(id);
  const stamp = id => '/assets/holiday-stamps.svg#'+id;
  const fmt = (e,short=false) => new Date(e.at).toLocaleDateString('en-CA',{
    timeZone:'UTC',month:short?'short':'long',day:'numeric',year:'numeric',weekday:short?undefined:'long'});
  const cache = new Map();
  const related = {
    braille:['Explore Unicode characters in Word Weave','/wordweave/'],
    logic:['Make a logic puzzle in Puzzle Press','/puzzlepress/'],
    literacy:['Find an odd story in an old newspaper','/oldnews-oddities/'],
    groundhog:['What happened after Shubenacadie Sam saw a shadow?','/field-notes/shubenacadie-sam-six-weeks-of-weather/'],
    valentine:['See how a first name changed over time','/namewaves/'],
    wildlife:['Follow a salmon run on the Sackville River','/field-notes/sackville-river-salmon-counts/'],
    clover:['Look for a hidden pattern in the stars','/starlines/'],
    easter:['Make a word hunt in Puzzle Press','/puzzlepress/'],
    fools:['Plan a forced perspective illusion','/photolab/illusionlab/'],
    earth:['Sort a Toronto lunch into three bins','/sortlunch/'],
    'mothers-day':['Edit a family photo in Photo Lab','/photolab/'],
    'fathers-day':['Find a player for an old home movie','/tapedeck/'],
    canada:['Find marine species on both Canadian coasts','/marinenames/'],
    emoji:['Read curious headlines in Old News Oddities','/oldnews-oddities/'],
    photo:['Try two instant film formats','/instantfilm/'],
    labour:['Compare the skills in two occupations','/jobadcompare/skilloverlap/'],
    pirate:['Find a wreck off Nova Scotia','/wrecks/'],
    reconciliation:['Read the Calls to Action','https://nctr.ca/about/truth-and-reconciliation-commission-of-canada-calls-to-action/'],
    halloween:['Explore Canadian ghost stories','/hauntatlas/'],
    remembrance:['Search the Canadian Virtual War Memorial','https://www.veterans.gc.ca/en/remembrance/memorials/canadian-virtual-war-memorial'],
    television:['Try the render race','/renderlab/'],
    oceans:['See Canadian tides','/tides/'],
    cookie:['Compare the cost of ingredients','/priceatlas/mealreceipt/'],
    christmas:['Christmas guide and printable gift tags','/topics/christmas-in-canada/'],
    february:['Compare Canadian holiday calendars','/holidays/'],
    victoria:['Explore the sky with Night Finder','/nightfinder/'],
    thanksgiving:['Price your ingredients in Meal Receipt','/priceatlas/mealreceipt/'],
    august:['Plan your food shopping in Meal Receipt','/priceatlas/mealreceipt/'],
    'new-year':['Compare the time through city windows','/windows/'],
    'boxing-day':['Look up a product recall','/recallradar/']
  };
  let list, current;
  function show(id,focus=false) {
    const event = list.find(e=>e.id===id) || list[0];
    current = event.id;
    $('pick').value = current;
    $('when').textContent = fmt(event);
    $('countdown').textContent = countdown(event);
    $('occasion-source').hidden = !event.observance;
    if (event.observance) $('occasion-source').href = event.observance;
    $('title').textContent = event.title;
    $('description').textContent = event.intro;
    $('emblem').setAttribute('href',stamp(current));
    document.title = event.title+' · Holiday Workshop · CoolCode.ca';
    document.documentElement.style.setProperty('--ink',event.ink);
    const [label,path] = related[current] || ['Compare provincial holiday calendars','/holidayclock/'];
    $('more').textContent = label+' →';
    $('more').href = path;
    const key = current + '-' + event.at;
    if (!cache.has(key)) {
      const panel = document.createElement('div');
      panel.dataset.activity = current;
      window.HolidayActivities[current](panel,event);
      cache.set(key,panel);
    }
    $('bench').replaceChildren(cache.get(key));
    for (const item of $('dates').children) {
      if (item.hash === '#'+current) item.setAttribute('aria-current','true');
      else item.removeAttribute('aria-current');
    }
    if (focus) {
      $('activity').focus({preventScroll:true});
      $('workbench').scrollIntoView({block:'start'});
    }
  }
  function refresh() {
    list=upcoming();
    $('dates').replaceChildren();
    $('pick').replaceChildren();
    for (const e of list) {
      $('pick').add(new Option(e.name,e.id));
      const a=document.createElement('a');
      a.href='#'+e.id;
      const days=e.days ? e.days===1 ? 'Tomorrow' : 'In '+e.days+' days' : 'Today';
      a.innerHTML='<svg viewBox="0 0 160 120" aria-hidden="true"><use href="'+stamp(e.id)+'"></use></svg>'+
        '<span><small>'+fmt(e,true)+' · '+days+'</small><b>'+e.name+'</b><span>'+e.title+' →</span></span>';
      a.onclick=ev=>{
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || ev.button!==0) return;
        ev.preventDefault();
        choose(e.id,true);
      };
      $('dates').append(a);
    }
    // Keep an open activity intact when a visitor works through midnight.
    if (!current) show(location.hash.slice(1));
    else if ($('bench').firstChild) {
      const selected=list.find(e=>e.id===current);
      $('pick').value=current;
      $('when').textContent=fmt(selected);
      $('countdown').textContent=countdown(selected);
      $('dates').querySelector('a[href="#'+current+'"]').setAttribute('aria-current','true');
    }
  }
  function choose(id,focus=false) {
    if (location.hash !== '#'+id) history.pushState(null,'','#'+id);
    show(id,focus);
  }
  function step(n) {
    const index=list.findIndex(e=>e.id===current);
    choose(list[(index+list.length+n)%list.length].id);
  }
  $('pick').onchange=()=>choose($('pick').value);
  $('prev').onclick=()=>step(-1);
  $('next').onclick=()=>step(1);
  $('today').onclick=()=>choose(list[0].id,true);
  window.addEventListener('hashchange',()=>{
    if (location.hash==='#calendar' || location.hash==='#activity') return;
    show(location.hash.slice(1));
  });
  window.addEventListener('coolcode:calendar-day',refresh);
  refresh();
  if (location.hash==='#calendar') $('calendar').scrollIntoView();
})();
