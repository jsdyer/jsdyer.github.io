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

  // Older responses had no review time. Leave the display blank in that case.
  if (location.origin !== 'https://coolcode.ca') return;
  const startDate = row => format.format(new Date(row.first+'T00:00:00Z')) + ' UTC';
  function display(row) {
    const opens = row?.opens?.checked ? row.opens : null;
    const value = opens ? String(opens.views).padStart(6,'0') : '—';
    const label = opens ? opens.views.toLocaleString('en-CA') +
      ' filtered opens since ' + startDate(opens) : 'Filtered opens unavailable';
    $('counter').textContent = value;
    $('counter').setAttribute('aria-label', label + '. How counting works');
    $('count-note').textContent = opens ? 'Since ' + startDate(opens) : 'Filtered opens unavailable. Retrying shortly.';
    $('count-time').textContent = opens ? (row.backup ? 'Saved snapshot · Reviewed ' : 'Reviewed ') + opens.checked.slice(0,16).replace('T',' ') + ' UTC' : '';
  }
  let pending = false;
  async function refreshCounter() {
    if (pending || document.hidden) return;
    pending = true;
    try {
      const {publicCount} = await import('/assets/page-count.mjs?v=6');
      display(await publicCount());
    } catch {
      display(null);
    } finally {
      pending = false;
    }
  }
  refreshCounter();
  document.addEventListener('visibilitychange', refreshCounter);
  setInterval(refreshCounter, 15 * 60000);
})();
