// Regenerate the bundled rules offline using a reviewed publicsuffix.org snapshot.
// Usage: node scripts/referral_suffixes.mjs /path/to/public_suffix_list.dat
import {readFileSync,writeFileSync} from 'node:fs';
import {domainToASCII} from 'node:url';
import {createHash} from 'node:crypto';
const raw=readFileSync(process.argv[2],'utf8');
const src=raw.split('// ===BEGIN ICANN DOMAINS===')[1]?.split('// ===END ICANN DOMAINS===');
if(src?.length!==2||!raw.includes('Mozilla Public')) throw Error('Expected the complete Public Suffix List');
const names=new Set();
for(const line of src[0].split('\n')){
  const text=line.split('//')[0].trim();
  if(!text)continue;
  const prefix=text.startsWith('!')?'!':text.startsWith('*.')?'*.':'';
  const name=domainToASCII(text.slice(prefix.length));
  if(!name || !/^[a-z0-9.-]+$/.test(name))throw Error('Invalid suffix');
  names.add(prefix+name);
}
if(names.size<5000 || !['co.uk','ca','*.ck','!www.ck'].every(s=>names.has(s)))throw Error('Incomplete suffix list');
const preamble=[
  '// ICANN rules from https://publicsuffix.org/list/public_suffix_list.dat',
  '// ASCII conversion and sorting by scripts/referral_suffixes.mjs. Private hosting names omitted.',
  '// Original SHA-256 '+createHash('sha256').update(raw).digest('hex'),
  ...raw.split('\n').filter(s=>s.startsWith('// VERSION:')||s.startsWith('// COMMIT:')),
  ...raw.trimStart().split('\n').slice(0,3)
];
const data='export const referralSuffixes=new Set("'+Array.from(names).sort().join(' ')+'".split(" "));';
writeFileSync(new URL('../metrics/referral-suffixes.mjs',import.meta.url),[...preamble,data,''].join('\n'));
