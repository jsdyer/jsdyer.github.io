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

  // Reading the cached total is independent of the optional page view counter.
  if (location.origin !== 'https://coolcode.ca') return;
  let pending = false;
  async function refreshCounter() {
    if (pending || document.hidden) return;
    pending = true;
    try {
      const {publicCount} = await import('/assets/page-count.mjs');
      const row = await publicCount();
      const range = [row.first,row.last].map(d=>format.format(new Date(d+'T00:00:00Z'))).join(' – ');
      $('counter').textContent = String(row.views).padStart(6,'0');
      $('counter').setAttribute('aria-label',row.views.toLocaleString('en-CA')+' all-time recorded page views');
      $('count-note').textContent = 'All recorded page views · '+range+' UTC. Read '+row.readAt.slice(0,16).replace('T',' ')+' UTC. The total can be cached for 15 minutes.';
    } catch {
      $('counter').textContent = '—';
      $('counter').setAttribute('aria-label','All-time page views unavailable');
      $('count-note').textContent = 'All-time page views unavailable. The counter will try again.';
    } finally {
      $('mini-counter').textContent = $('counter').textContent;
      pending = false;
    }
  }
  refreshCounter();
  document.addEventListener('visibilitychange', refreshCounter);
  setInterval(refreshCounter, 900000);
})();
