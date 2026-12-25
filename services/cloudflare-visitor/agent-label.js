// For private aggregate reports only. This describes a declaration, never a verdict.
// Order matters: a crawler can also claim Chrome, Safari and a script library.
const agentProducts=new Map(`
  Googlebot Googlebot-Image Googlebot-Video GoogleOther Google-InspectionTool Mediapartners-Google
  AdsBot-Google AdsBot-Google-Mobile APIs-Google Google-Read-Aloud Google-CloudVertexBot Google-Safety
  Storebot-Google Bingbot BingPreview adidxbot MicrosoftPreview msnbot
  OAI-SearchBot OAI-AdsBot GPTBot ChatGPT-User Amzn-SearchBot Amzn-User ClaudeBot Claude-SearchBot Claude-User PerplexityBot Perplexity-User
  Amazonbot Applebot Bytespider facebookexternalhit meta-externalagent meta-externalfetcher CCBot
  archive.org_bot ia_archiver DuckDuckBot DuckAssistBot Baiduspider PetalBot YandexBot Slurp Qwantbot
  MojeekBot Bravebot AhrefsBot AhrefsSiteAudit SemrushBot MJ12bot DotBot DataForSeoBot
  Twitterbot LinkedInBot Slackbot-LinkExpanding Slackbot Discordbot TelegramBot Pinterestbot SkypeUriPreview
  bot crawler spider HeadlessChrome PhantomJS Playwright Puppeteer Selenium Chrome-Lighthouse Lighthouse
  python-requests python-httpx Python-urllib node-fetch Go-http-client curl wget Scrapy
  Edge Opera SamsungBrowser Firefox Chromium Chrome Safari
`.trim().split(/\s+/).map((name,rank)=>[name.toLowerCase(),{name,rank}]));
const agentAliases=new Map([['edg','edge'],['edga','edge'],['edgios','edge'],['opr','opera'],
  ['fxios','firefox'],['crios','chrome']]);

function agentLabel(request) {
  const header=(request.headers.get('User-Agent')||'').slice(0,1024);
  if(!header.trim())return 'Unknown';
  // Strip contact links before tokenizing. Never persist an arbitrary product,
  // device, URL, comment, build number, minor version or unparsed substring.
  const tokens=header.replace(/(?:[a-z][a-z0-9+.-]{0,18}:)?\/\/\S+|mailto:\S+/gi,' ').split(/[\s();,]+/);
  const major=value=>/^(0|[1-9]\d{0,2})(?:\.\d{1,9}){0,4}$/.exec(value)?.[1];
  let pick,version,safariVersion;
  for(const [i,token] of tokens.entries()){
    const [product,raw,extra]=token.split('/',3);
    const key=product.toLowerCase();
    if(extra!==undefined)continue;
    if(key==='version')safariVersion=major(raw);
    const record=agentProducts.get(agentAliases.get(key)||key);
    if(!record || (pick && pick.rank<=record.rank))continue;
    pick=record;
    version=major(raw ?? (key==='slackbot-linkexpanding'?tokens[i+1]:undefined));
  }
  if(!pick)return 'Other';
  // Safari/605 identifies a rendering build, not the browser's release.
  if(pick.name==='Safari')version=safariVersion;
  return pick.name+(version?'/'+version:'');
}
