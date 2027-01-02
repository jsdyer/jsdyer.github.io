// Keep the guide beside the choices it explains, including before the first
// filtered request finishes. No response data or session state in URLs.
import {actionExplanation,actionScope,actionCoverage} from './action-reach.mjs';
export const reports = new Map([
  ['statistics','Overview'], ['growth','Tool growth'], ['search-referrals','Search referrals'],
  ['referrers','Referrers'], ['country-map','Country map'],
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
  add(section,'h4','What does each traffic filter show?');
  const counters=add(section,'dl');
  add(counters,'dt','Filtered opens');
  add(counters,'dd','The original eligible opens before burst and crawl checks. This filter excludes detected automation, every refresh and loads with an unknown navigation type. A page loaded by going back or forward can count. There is no timed cooldown. The browser labels a refresh as a reload. Following a link normally counts as a navigation whether you use the same tab or open a new one. No tab ID is saved.');
  add(counters,'dt','Filtered pageviews');
  add(counters,'dd','Choose “Exclude detected automation” to include refreshes and other loads without a known navigation type. Detected bots are still excluded.');
  add(counters,'dt','All recorded views');
  add(counters,'dd','Every pageview recorded by the counter, including detected bots, refreshes and older views that predate screening.');
  add(counters,'dt','Automation only');
  add(counters,'dd','Browser reports flagged as automated. Includes flagged refreshes and flagged views with unknown navigation. Older views from before screening are left out.');
  add(counters,'dt','Refreshes only');
  add(counters,'dd','Browser reports marked as reloads that passed automation screening. Reopening a link can count as another open, even in the same tab.');
  add(section,'p','The homepage counts eligible opens after removing suspicious bursts and distributed crawls. Overview shows the original and adjusted totals for tools and site pages together. Older dates have fewer checks where the minute records have expired.');
  add(section,'p','The filters overlap. Opening a tool and refreshing twice gives 1 filtered open, 2 refreshes, 0 flagged views and 3 pageviews in both the filtered and all recorded totals, assuming all reports arrive with known navigation and pass screening. The counters started on different dates, so subtracting all-time totals cannot tell you how many people refreshed.');
  add(section,'p','First interactions count the first mouse, touch or key press on a visible page within 30 minutes of a filtered open. We count the press when it happens, even if the page opened in the previous period.');
  const http=add(section,'p');
  add(http,'a','HTTP requests').href='#edge-requests';
  http.append(' are measured separately. Cloudflare can see direct downloads, requests with JavaScript off and 404 responses. A single page can make many requests. The browser filters leave this series unchanged.');
  add(section,'h4','What can the counter miss?');
  add(section,'p','The counter receives browser reports. A page request with JavaScript off, a blocked report or a direct file download can be invisible in every view count. GitHub Pages serves the site. The visitor API sees only requests sent to it.');
  add(section,'p','Browser 404 reports ended on December 25, 2026. The old error page sent a separate report when its script ran. The scheduled Cloudflare import now counts 404 responses for pages and files even when a crawler skips JavaScript. We save hourly totals and daily groups, which can be sampled. These reports overlap on the changeover date.');
  const grid=add(section,'div');
  grid.className='report-history';
  const daily=add(grid,'div');
  add(daily,'h4','Saved by day');
  add(daily,'p','Page and tool views, filtered opens, reloads, first interactions, first meaningful actions, related question displays and clicks, and signs of automation. We also keep separate totals for software names and major versions, crawler network checks, referrers, countries and networks. Overview keeps visitor API errors and historical browser 404 reports by category.');
  add(daily,'p','Pick a period of up to 365 days. Each measure starts on its own launch date. A day starts at midnight UTC.');
  add(daily,'p','For up to 7 UTC dates we estimate unique IPs per tool for views and for meaningful actions. We combine temporary counters across the dates. Compare saved tool counts keeps a daily snapshot of 48-hour and seven-date filtered rankings, including estimates where available. The temporary counters expire. Daily action and view totals remain available.');
  const recent=add(grid,'div');
  add(recent,'h4','48-hour buffer');
  add(recent,'p','Minute charts, estimated network addresses, visitor API errors by minute, and the breakdown of a spike by tool, network, browser and type of visit.');
  add(recent,'p','The buffer gives the scanner time to catch up if it misses a run. Routine detail expires as each minute ages. Daily totals remain.');
  const kept=add(section,'p');
  const cases=add(kept,'a','The private incident archive');
  cases.href='#incidents';
  kept.append(' keeps selected minutes permanently. Every 15 minutes the scanner looks for five-minute bursts of 10 views on a tool or the combined site pages, 20 across at least five tools, or 10 recorded visitor API errors. Earlier bursts could also include browser 404 reports. These are reasons to investigate. A popular link can qualify too.');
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
    ['IPs with a meaningful action',actionExplanation+' '+actionScope+' '+actionCoverage+' Choose up to seven UTC days or an hourly period up to 48 hours. Data Drawer has the same ranking under Website. Choose Most first meaningful actions for longer periods.'],
    ['Estimated IPs','An estimate of distinct network addresses. People on the same Wi-Fi can share one. One person can use several. We keep combined counters without saving exact addresses.'],
    ['Network (ASN)','An autonomous system number identifies a network, such as an internet provider or a hosting company. It can serve many customers.'],
    ['User agent','The software name a browser or program reports. We check the full text for signs of automation, keep a recognised product and major version such as Googlebot/2 when available and discard the text. These names can be imitated.'],
    ['Crawler network check','We compare the connection with the address list published for the claimed crawler name when available. A match supports the claim but cannot establish who sent the request or why. Cloudflare’s separate bot signal can recognise automation without confirming the name.'],
    ['Referrer','The last site the browser reported before a page opened. Referrers pairs the sitewide counter with a separate Cloudflare sample of public paths by domain. The counts cannot be linked to individual visitors.']
  ]) {
    add(entries,'dt',name);
    add(entries,'dd',detail);
  }
  const ranking=add(section,'p','Start with ');
  add(ranking,'a','Tool rankings').href='#tool-rankings';
  ranking.append(' and choose Filtered opens. Rank outside peak sets aside each tool’s busiest UTC day or, for hourly reports, its busiest five minutes. This changes the order only. Even a legitimate share can cause a spike.');
  const interest=add(section,'p','For a longer comparison, open ');
  add(interest,'a','Data Drawer').href='#data-drawer';
  interest.append(' and rank tools by days with filtered opens, first interactions or crawler traffic. Private tool counts include small numbers that Robot Watch leaves out.');
  add(section,'a','See crawler checks under User agents').href='#user-agents';
}
