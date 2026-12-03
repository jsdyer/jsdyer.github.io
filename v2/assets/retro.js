(() => {
  const $ = id => document.getElementById(id);
  const sites = JSON.parse($('weekly-sites').textContent);
  const day = 86400000, monday = Date.UTC(2026,10,30);
  const format = new Intl.DateTimeFormat('en-CA',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  function weekly() {
    const week = Math.floor((Date.now()-monday)/(7*day));
    const [id,name,url,description] = sites[((week % sites.length)+sites.length)%sites.length];
    $('week-date').textContent = 'Week of ' + format.format(monday+week*7*day) + ' · Changes Mondays';
    $('week-site').textContent = name;
    $('week-site').href = url;
    $('week-copy').textContent = description;
    $('week-record').href = '/directory/#'+id;
  }
  weekly();
  window.addEventListener('pageshow',weekly);
  document.addEventListener('visibilitychange',weekly);
  setInterval(weekly,60000);

  // The preview reads one cached aggregate. It sends no pageview or visitor ID.
  if (location.origin !== 'https://coolcode.ca') return;
  fetch('https://coolcode-preview-counter.jeffdyer.workers.dev/total',{
    credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'
  }).then(r => r.ok ? r.json() : null).then(row => {
    if (!Number.isSafeInteger(row?.views) || row.views < 0) return;
    const range = [row.first,row.last].map(d=>format.format(new Date(d+'T00:00:00Z'))).join(' – ');
    $('counter').textContent = String(row.views).padStart(6,'0');
    $('mini-counter').textContent = $('counter').textContent;
    $('counter').setAttribute('aria-label',row.views.toLocaleString('en-CA')+' recorded page views');
    $('count-note').textContent = 'Recorded page views · '+range+' UTC · Cached up to 15 minutes';
  }).catch(()=>{ /* The dated snapshot remains visible when offline. */ });
})();
