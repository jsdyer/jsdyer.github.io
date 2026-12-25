import {SERVICE} from './service.mjs';

// Each path contributes to at most one group. These describe the shape of
// a missing resource, not the intent of whoever requested it.
function parsePath(value) {
  const raw=typeof value==='string'?value.split(/[?#]/,1)[0]:'';
  let path, malformed=typeof value!=='string'||raw.length>8192;
  const bounded=raw.slice(0,8192);
  try {
    path=decodeURIComponent(bounded);
  } catch {
    // Still recognise excluded ASCII prefixes if a later segment is broken.
    path=bounded.replace(/%([a-f\d]{2})/gi,(_,pair)=>String.fromCharCode(parseInt(pair,16)));
    malformed=true;
  }
  if (/[\x00-\x1f\x7f-\x9f\\]/.test(path)||/\/{3,}|(?:^|\/)\.{1,2}(?:\/|$)/.test(path)) malformed=true;
  return {path:path.toLowerCase(),malformed};
}

function classify({path,malformed}) {
  if (malformed) return 'malformed';
  const parts=path.split('/').filter(Boolean);
  if (parts.length>128) return 'malformed';
  const file=parts.at(-1)||'';
  const has=pattern=>parts.some(part=>pattern.test(part));

  // Specific directory and filename conventions take precedence over
  // extensions shared with ordinary downloads or server scripts.
  if (has(/^\.(?:git|hg|svn|bzr|gitignore|gitattributes|gitmodules|hgignore)$/)) return 'repository';
  if (has(/^\.(?:env|htpasswd|htaccess|netrc|npmrc|ssh|aws|config|credentials|secrets)(?:\.|$)/) ||
      /\.(?:config|conf|ini|cfg|pem|key|p12|pfx|keystore|kdbx)$/.test(file) ||
      /(?:^|[-_.])(?:config|settings|credentials?|secrets?)\.(?:php\d?|json|ya?ml|toml|xml|js|py|rb)(?:\.[\w-]+)?$/.test(file)) return 'config';
  if (has(/^\.well-known$/) || /^(?:robots|humans|ads|security)\.txt$|^sitemap(?:[-_.][\w-]+|\d+)?\.xml(?:\.gz)?$/.test(file) ||
      /^(?:rss|atom|feed)(?:\.xml)?$|\.webmanifest$/.test(file)) return 'discovery';
  if (has(/^\./)) return 'hidden';
  if (has(/^(?:backups?|dumps?)$/) || /~$|\.(?:bak|backup|old|orig|save|swp|dump|sql)(?:\.(?:gz|bz2|xz|zip|zst))?$/.test(file) ||
      /(?:^|[._-])(?:backup|dump)s?(?:[._-]\d{1,8})*\.(?:tar\.)?(?:gz|bz2|xz|zip|zst|tgz|tar|7z)$/.test(file)) return 'backup';
  if (has(/^(?:wp-(?:admin|login|content|includes|json)|xmlrpc\.php|wordpress|joomla|drupal)(?:\.|$)/)) return 'cms';
  if (has(/^(?:admin|administrator|phpmyadmin|manager|management|dashboard|login|sign-in|signin|auth|oauth2?)(?:\.|$)/)) return 'admin';
  if (has(/^(?:api(?:-?v\d+)?|graphql|rest|rpc|openapi|swagger)(?:\.|$)/)) return 'api';
  if (has(/^cgi-bin$|\.(?:php\d?|phtml|aspx?|ashx|jspx?|cgi|fcgi|cfm|pl|py|rb|sh)$/)) return 'script';
  if (/\.(?:[cm]?js|css|map|wasm|png|gif|jpe?g|webp|avif|svgz?|ico|woff2?|ttf|otf|eot|mp[34]|webm|ogg|wav|m4a|mov)$/.test(file)) return 'asset';
  if (/\.(?:jsonl?|ndjson|geojson|csv|tsv|xml|ya?ml|txt|md|pdf|docx?|xlsx?|pptx?|ods|odt|parquet|sqlite3?|db|zip|gz|tgz|tar|bz2|xz|zst|7z|rar)$/.test(file)) return 'data';
  return 'page';
}

// Pure entry point, including for a future HTTP collector.
export function missingKind(path) {
  return classify(parsePath(path));
}

function reportMissing() {
  if (!SERVICE || window.top!==window || location.origin!=='https://coolcode.ca' ||
      navigator.globalPrivacyControl===true || navigator.doNotTrack==='1' || window.doNotTrack==='1') return;
  const parsed=parsePath(location.pathname);
  if (/^\/+(?:404(?:\.html)?\/*$|(?:noticeguide|pwncheck-kanon|admin|metrics|report)(?:\/|$))/.test(parsed.path.replaceAll('\\','/'))) return;
  // No visitor ID, path, query, referrer, pageview or interaction event.
  fetch(SERVICE+'/event',{method:'POST',body:JSON.stringify({type:'missing',kind:classify(parsed)}),
    headers:{'Content-Type':'text/plain'},credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(()=>{});
}
if (typeof document!=='undefined') {
  if(document.prerendering)document.addEventListener('prerenderingchange',reportMissing,{once:true});
  else reportMissing();
}
