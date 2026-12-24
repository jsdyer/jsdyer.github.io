import {referralSuffixes} from './referral-suffixes.mjs';

// Accept a canonical ASCII hostname only. Keep one label above the longest
// ICANN suffix. Never retain accounts at shared private hosting services.
export function referralDomain(host) {
  if(typeof host!=='string'||host.length>253||host.length<3)return '';
  const parts=host.split('.');
  if(parts.some(label=>!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)))return '';
  let suffix=-1;
  for(let i=parts.length-1;i>=0;i--){
    const tail=parts.slice(i).join('.');
    if(referralSuffixes.has('!'+tail)){suffix=i+1;break;}
    if(referralSuffixes.has(tail)||(i+1<parts.length&&referralSuffixes.has('*.'+parts.slice(i+1).join('.'))))suffix=i;
  }
  if(suffix<=0)return '';
  const label=parts[suffix-1];
  // Discard long opaque or numeric labels, even on a public suffix.
  if(/^[0-9]+$/.test(label)||/^[0-9a-f]{16,}$/.test(label))return '';
  return parts.slice(suffix-1).join('.');
}
