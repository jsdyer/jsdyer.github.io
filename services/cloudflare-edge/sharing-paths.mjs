// The owner report needs a public route, never the visitor's whole URL.
// Keep this check on the collection side, before any aggregate is written.
import {browserTools} from './inventory.mjs';
import {referralDomain} from '../../metrics/referral-site.mjs';

const sections = new Set([
  'about','api','ask','connections','crawl-study','datasets','directory','explore',
  'facts','feed','field-notes','latest','lessons','link','news','places','results',
  'site-map','sources','thanks','topics','updates','v1','v2'
]);
const excluded = new Set(['admin','site','noticeguide','pwncheck-kanon']);
const editorialExceptions=new Set([
  '/billclock/results/private-members-bills-44th-parliament/',
  '/dnslens/email-dns-check/',
  '/priceatlas/cart-flip/',
  '/headlinevault/search/bank-fraud-1900/',
  '/headlinevault/search/canadian-railways-1900/',
  '/headlinevault/search/halifax-explosion-1917/',
  '/headlinevault/search/wireless-telegraph-1900/'
]);
const sensitive = /^(?:accounts?|admin|api|auth|authorize|callback|cart|checkout|confirm|dashboard|download|email|go|inbox|invites?|keys?|log-?in|log-?out|mail|messages?|oauth2?|orders?|out|passwords?|payments?|preferences|private|profiles?|recover|redirect|reset|search|secrets?|sessions?|settings|sign-?in|sign-?up|sso|tokens?|unlock|unsubscribe|url|users?|verify)(?:[._-]|$)/i;

function cleanPath(value) {
  // Do not decode or resolve segments. Both operations can turn a seemingly
  // simple route into another path or into an external network reference.
  if(typeof value!=='string'||value.length>2048)return '';
  const p=value.split(/[?#]/,1)[0];
  if(p.length>240||!/^\/[a-zA-Z0-9._/-]*$/.test(p)||p.includes('//')||p.includes('..'))return '';
  return p;
}

function slug(part) {
  return part.length<=90 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(part) &&
    !sensitive.test(part) && !/\d{11}|[a-z0-9]{23}|[0-9a-f]{12}|(?:^|-)(?:token|secret|apikey|oauth|session|password)(?:-|$)/.test(part) &&
    !part.split('-').some(word=>word.length>=13&&/\d/.test(word));
}

export function classifyLanding(requestPath) {
  const path=cleanPath(requestPath).replace(/\/index\.html$/, '/');
  if(path==='/')return '/';
  const [root,...rest]=path.slice(1).replace(/\/$/,'').split('/');
  if(excluded.has(root)||(!browserTools.has(root)&&!sections.has(root)))return '';
  if(!rest.length)return '/'+root+'/';
  if(rest.length>3||root==='api')return '';
  if(editorialExceptions.has(path))return path;

  // A small number of public record types use a fixed-format identifier.
  if(/^\/(?:lakeprofiles\/stocking|transitreceipt\/feeds)\/[a-f0-9]{16}\/$/.test(path))return path;
  if(/^\/blockedorgone\/domains\/(?:archive\.org|twitter\.com|www\.instagram\.com|www\.wikipedia\.org)\/$/.test(path))return path;
  if(path.endsWith('.html'))rest[rest.length-1]=rest.at(-1).slice(0,-5);
  if(!rest.every(slug))return '';
  return path.endsWith('/')||path.endsWith('.html')?path:path+'/';
}

// Avoid personal subdomains and hosted tenants. A readable registered
// domain alone is still useful when a host or path cannot be shown safely.
const publicPrefix=/^(?:www|www2|m|blog|news|forum|forums|docs|support|community|en|fr|archive)$/;
const publicSection=/^(?:about|articles?|archive|blog|community|docs|en|events?|forum|forums|fr|guides?|help|history|learn|links?|news|newsletter|pages?|p|posts?|press|projects?|publications?|reference|releases?|resources?|reviews?|stories|t|tech|tools?|topics?|wiki|20\d{2})$/;
const privateSite=new Set(['chatgpt.com','claude.ai','perplexity.ai','grok.com','deepseek.com',
  'mistral.ai','outlook.com','gmail.com','dropbox.com',
  'notion.so','slack.com','discord.com','messenger.com','t.co','bit.ly','tinyurl.com']);

function sourcePath(host,domain,path) {
  const prefix=host===domain?'':host.slice(0,-domain.length-1);
  if((prefix&&!publicPrefix.test(prefix))||privateSite.has(domain))return false;
  const parts=path.slice(1).replace(/\/$/,'').split('/');
  if(parts.length>8||parts.some(s=>!s||sensitive.test(s)||
    /^(?:gh[pousr]_|github_pat_|sk-|xox[baprs]-|eyJ)/i.test(s)||
    /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(s)))return false;

  // Recognise concrete post routes, never a profile, group home or link shim.
  if(domain==='facebook.com')
    return /^\/(?:groups\/[a-z0-9][a-z0-9.]{0,59}\/(?:posts|permalink)|[a-z0-9][a-z0-9.]{0,59}\/posts)\/[1-9]\d{0,20}\/?$/i.test(path);
  if(domain==='reddit.com')
    return /^\/r\/[a-z0-9_]{2,24}\/comments\/[a-z0-9]{3,10}(?:\/[a-z0-9_]{1,90})?\/?$/i.test(path);
  if(domain==='github.com') {
    if(prefix&&prefix!=='www')return false;
    if(parts.length===1)return parts[0]==='jsdyer';
    const [owner,repo,route,id,...files]=parts;
    if(!/^[a-z0-9-]{1,39}$/i.test(owner)||!repo||!/^[a-z0-9][a-z0-9_.-]{0,64}$/i.test(repo)||
      /[0-9a-f]{12}|\d{11}/i.test(owner+repo))return false;
    if(!route)return true;
    if(/^(?:issues|pull|discussions)$/.test(route))return !!id&&/^\d{1,8}$/.test(id)&&!files.length;
    return ['tree','blob'].includes(route)&&['main','master'].includes(id)&&files.length>0&&
      files.every(s=>/^[a-z0-9][a-z0-9_.-]{0,49}$/i.test(s)&&!/[a-z0-9]{20}|[0-9a-f]{12}/i.test(s));
  }

  // Only article-like routes. Unknown, encoded, opaque and account paths
  // stay grouped by domain. A query or fragment never becomes part of a key.
  if(!publicSection.test(parts[0]) && !(parts.length===1 && parts[0].includes('-')))return false;
  return parts.every((s,i)=>{
    const word=s.toLowerCase().replaceAll('_','-');
    return slug(i===parts.length-1?word.replace(/\.(?:html?|php)$/,''):word);
  });
}

export function classifyReferrer(refererHost,refererScheme,refererPath) {
  if(typeof refererHost!=='string'||!/^[a-zA-Z0-9.-]{1,254}$/.test(refererHost))return null;
  const host=refererHost.toLowerCase().replace(/\.$/,'');
  const domain=referralDomain(host);
  if(!domain||domain==='coolcode.ca')return null;
  if(host.includes('xn--')) {
    try { if(new URL('https://'+host).hostname!==host)return null; }
    catch { return null; }
  }
  const path=cleanPath(refererPath);
  if(refererPath==null||refererPath===''||path==='/')return {domain,url:'',status:'domain'};
  const scheme=typeof refererScheme==='string'?refererScheme.toLowerCase().replace(/:$/,''):'';
  if((scheme==='https'||scheme==='http')&&path&&sourcePath(host,domain,path))
    return {domain,url:scheme+'://'+host+path,status:'path'};
  return {domain,url:'',status:'withheld'};
}
