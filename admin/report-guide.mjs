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
  const edge=document.createElement('a');
  edge.href='#edge-requests';
  edge.textContent='HTTP requests';
  nav.append(edge);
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
  intro.append('The counter also saves unusual bursts automatically, even if you never open Admin.');
  add(section,'h4','Why are there three view counts?');
  const counters=add(section,'dl');
  add(counters,'dt','Filtered opens');
  add(counters,'dd','The homepage number. It excludes detected automation, every refresh and loads with an unknown navigation type. A page loaded by going back or forward can count. There is no timed cooldown. The browser labels a refresh as a reload. Following a link normally counts as a navigation whether you use the same tab or open a new one. No tab ID is saved.');
  add(counters,'dt','Filtered pageviews');
  add(counters,'dd','Choose “Exclude detected automation” to include refreshes and other loads without a known navigation type. Detected bots are still excluded.');
  add(counters,'dt','All recorded views');
  add(counters,'dd','Every pageview recorded by the counter, including detected bots, refreshes and older views that predate screening.');
  add(section,'p','For example, opening a tool and refreshing it twice gives 1 filtered open and 3 pageviews in each of the other two counts, assuming all three loads arrive, have a known navigation type and pass screening. The counters started on different dates, so subtracting all-time totals cannot tell you how many people refreshed.');
  const http=add(section,'p');
  add(http,'a','HTTP requests').href='#edge-requests';
  http.append(' are a separate fourth measure. Cloudflare can see direct downloads, requests with JavaScript off and 404 responses. A single page can make many requests. The browser filters leave this series unchanged.');
  add(section,'h4','What can the counter miss?');
  add(section,'p','The counter receives browser reports. A page request with JavaScript off, a blocked report or a direct file download can be invisible in every view count. GitHub Pages serves the site. The visitor API sees only requests sent to it.');
  add(section,'p','A browser that runs the missing-page script can report a category such as a configuration path. A scanner that simply reads the response is invisible here. An error on the visitor API is a separate event and can be unrelated to a burst.');
  const grid=add(section,'div');
  grid.className='report-history';
  const daily=add(grid,'div');
  add(daily,'h4','Saved by day');
  add(daily,'p','Page and tool views, filtered opens, reloads, first interactions and signs of automation. We also keep separate totals for software names and major versions, crawler network checks, referrers, countries and networks. Overview shows separate daily counts of missing pages and visitor API errors by category.');
  add(daily,'p','Pick a period of up to 365 days. Each measure starts on its own launch date. A day starts at midnight UTC.');
  const recent=add(grid,'div');
  add(recent,'h4','48-hour buffer');
  add(recent,'p','Minute charts, estimated network addresses, missing pages and API errors by minute, and the breakdown of a spike by tool, network, browser and type of visit.');
  add(recent,'p','The buffer gives the scanner time to catch up if it misses a run. Routine detail expires as each minute ages. Daily totals remain.');
  const kept=add(section,'p');
  const cases=add(kept,'a','The private incident archive');
  cases.href='#incidents';
  kept.append(' keeps selected minutes permanently. Every 15 minutes the scanner looks for five-minute bursts of 10 views on a tool or the combined site pages, 20 across at least five tools, or 10 unusual requests. These are reasons to investigate. A popular link can qualify too.');
  const archive=add(section,'p');
  const link=add(archive,'a','Robot Watch');
  link.href='/robotwatch/';
  archive.append(' keeps summaries of major bursts on eligible public tools. Its threshold is 100 views on one tool in five minutes. Its public summaries omit the private minute records.');
  const dailyBots=add(section,'p');
  add(dailyBots,'a','Everyday crawlers').href='/robotwatch/#crawlers';
  dailyBots.append(' also covers quiet days. Choose a company to see which crawler names it includes. Daily public figures wait at least 24 hours after midnight UTC and require ten tool views per name.');
  add(section,'h4','What do the numbers mean?');
  const entries=add(section,'dl');
  for (const [name,detail] of [
    ['First interaction','The first browser-trusted press on a visible tool page within 30 minutes of an eligible open. A swipe start, right-click or Tab key counts, even on blank space. Moving the pointer or scrolling with the wheel alone does not. Opens and presses are counted separately. Matching totals cannot tell us that every visitor interacted.'],
    ['Estimated IPs','An estimate of distinct network addresses. People on the same Wi-Fi can share one. One person can use several. We keep combined counters without saving exact addresses.'],
    ['Network (ASN)','An autonomous system number identifies a network, such as an internet provider or a hosting company. It can serve many customers.'],
    ['User agent','The software name a browser or program reports. We check the full text for signs of automation, keep a recognised product and major version such as Googlebot/2 when available and discard the text. These names can be imitated.'],
    ['Crawler network check','We compare the connection with the address list published for the claimed crawler name when available. A match supports the claim but cannot establish who sent the request or why. Cloudflare’s separate bot signal can recognise automation without confirming the name.'],
    ['Referrer','The last site the browser shared before a page opened. We count by day across CoolCode, so a site name can’t explain a particular tool or minute.']
  ]) {
    add(entries,'dt',name);
    add(entries,'dd',detail);
  }
  const interest=add(section,'p','To compare steady use with one busy day, open ');
  add(interest,'a','Data Drawer').href='#data-drawer';
  interest.append(' and rank tools by days with filtered opens, first interactions or crawler traffic. Private tool counts include small numbers that Robot Watch leaves out.');
  add(section,'a','See crawler checks under User agents').href='#user-agents';
}
