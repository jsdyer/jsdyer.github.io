import {SERVICE} from './service.mjs';

// Only classify the path locally. The server receives a fixed category.
// The error page has no normal pageview or engagement counter.
export function missingKind(path) {
  if (/(?:^|\/)(?:\.(?:env|htpasswd|htaccess)(?:[./]|$)|\.git(?:\/|$)|wp-config\.php|web\.config|config\.php)/i.test(path)) return 'config';
  if (/(?:^|\/)(?:wp-(?:admin|login|content|includes|json)\b|xmlrpc\.php|wordpress\b)/i.test(path)) return 'cms';
  if (/(?:^|\/)(?:admin|phpmyadmin|manager|administrator)(?:\/|$|\.)/i.test(path)) return 'admin';
  if (/\.(?:js|mjs|css|png|jpeg|jpg|webp|svg|ico|woff2?|map|json)$/i.test(path)) return 'asset';
  return 'page';
}
function reportMissing() {
  if (!SERVICE || window.top!==window || location.origin!=='https://coolcode.ca' ||
      navigator.globalPrivacyControl===true || navigator.doNotTrack==='1' || window.doNotTrack==='1' ||
      /^\/(?:404(?:\.html)?\/?$|(?:noticeguide|pwncheck-kanon|admin|metrics|report)(?:\/|$))/i.test(location.pathname)) return;
  fetch(SERVICE+'/event',{method:'POST',body:JSON.stringify({type:'missing',kind:missingKind(location.pathname)}),
    headers:{'Content-Type':'text/plain'},credentials:'omit',referrerPolicy:'no-referrer',keepalive:true}).catch(()=>{});
}
if (typeof document!=='undefined') {
  if(document.prerendering)document.addEventListener('prerenderingchange',reportMissing,{once:true});
  else reportMissing();
}
