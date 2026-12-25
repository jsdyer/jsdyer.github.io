// Keep the guide beside the choices it explains, including before the first
// filtered request finishes. No response data or session state in URLs.
export const reports = new Map([
  ['statistics','Overview'], ['referrers','Referrers'], ['country-map','Country map'],
  ['networks','Networks (ASN)'], ['user-agents','User agents'],
  ['tool-rankings','Tool rankings'], ['spikes','Spikes'], ['incidents','Incident archive'],
  ['counting','What we keep']
]);

export function reportNavigation(root) {
  const nav = document.createElement('nav');
  nav.setAttribute('aria-label','Traffic reports');
  nav.className='report-links';
  for (const [id,label] of reports) {
    const link=document.createElement('a');
    link.textContent=label;
    link.href='#'+id;
    if (id!=='statistics') link.id=id;
    nav.append(link);
  }
  root.append(nav);
  return id=>{
    for (const item of nav.children) {
      if (item.hash==='#'+id) item.setAttribute('aria-current','location');
      else item.removeAttribute('aria-current');
    }
  };
}

export function reportGuide(section) {
  function add(parent,tag,text) {
    const node=document.createElement(tag);
    if (text) node.textContent=text;
    parent.append(node);
    return node;
  }
  const intro=add(section,'p');
  add(intro,'strong','You don’t have to check in to save daily totals. ');
  intro.append('The counter saves them automatically. A background job saves unusual bursts automatically, even if you never open Admin.');
  const grid=add(section,'div');
  grid.className='report-history';
  const daily=add(grid,'div');
  add(daily,'h4','Saved by day');
  add(daily,'p','Page and tool views, filtered opens, reloads, first interactions and signs of automation. We also keep separate totals for software names and major versions, referrers, countries and networks.');
  add(daily,'p','Pick a period of up to 365 days. Each measure starts on its own launch date. A day starts at midnight UTC.');
  const recent=add(grid,'div');
  add(recent,'h4','48-hour buffer');
  add(recent,'p','Minute charts, estimated network addresses, unusual request counts and the breakdown of a spike by tool, network, browser and type of visit.');
  add(recent,'p','The buffer gives the scanner time to catch up if it misses a run. Routine detail expires as each minute ages. Daily totals remain.');
  const kept=add(section,'p');
  const cases=add(kept,'a','The private incident archive');
  cases.href='#incidents';
  kept.append(' keeps selected minutes permanently. Every 15 minutes the scanner looks for five-minute bursts of 10 views on a tool or the combined site pages, 20 across at least five tools, or 10 unusual requests. These are reasons to investigate. A popular link can qualify too.');
  const archive=add(section,'p');
  const link=add(archive,'a','Robot Watch');
  link.href='/robotwatch/';
  archive.append(' keeps summaries of major bursts on eligible public tools. Its threshold is 100 views on one tool in five minutes. Its public summaries omit the private minute records.');
  add(section,'h4','What do the numbers mean?');
  const entries=add(section,'dl');
  for (const [name,detail] of [
    ['Filtered opens','A page opened without a recognised bot signal. We leave out refreshes and loads where the browser didn’t say how the page opened. A return by back or forward can count.'],
    ['First interaction','The first tap, mouse press or key press reported on an eligible tool page within 30 minutes. A reader can find an answer without touching anything. A script can mimic a click.'],
    ['Estimated IPs','An estimate of distinct network addresses. People on the same Wi-Fi can share one. One person can use several. We keep combined counters without saving exact addresses.'],
    ['Network (ASN)','An autonomous system number identifies a network, such as an internet provider or a hosting company. It can serve many customers.'],
    ['User agent','The software name a browser or program reports. We check the full text for signs of automation, keep a recognised product and major version such as Googlebot/2 when available and discard the text. These names can be imitated.'],
    ['Referrer','The last site the browser shared before a page opened. We count by day across CoolCode, so a site name can’t explain a particular tool or minute.']
  ]) {
    add(entries,'dt',name);
    add(entries,'dd',detail);
  }
}
