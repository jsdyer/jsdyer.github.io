// Only this fixed public resource is read. Search terms, IDs and filters stay local.
import * as z from 'zod/v4';

export const URL_CATALOGUE = 'https://coolcode.ca/api/v1/tools.json';
const maxBytes = 4 * 1024 * 1024;
export const slug = z.string().max(100).regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/);
export const access = z.enum(['browser', 'install']);
const text = z.string().min(1).max(1000).regex(/^[^\x00-\x1f\x7f]+$/);
const repo = z.string().max(500).regex(/^https:\/\/github\.com\/jsdyer\/[a-zA-Z0-9_./-]+(?:#readme)?$/)
  .refine(url => !url.split('/').some(segment => segment === '.' || segment === '..'));
const item = z.object({
  id:slug, title:text, description:text, category:slug, access,
  url:z.string().max(500), source:repo, tags:z.array(text).max(1500)
}).refine(t => t.access === 'browser' ? t.url === 'https://coolcode.ca/' + t.id + '/' : repo.safeParse(t.url).success);
const count = z.int().positive().max(10000);
const format = z.object({
  schema:z.literal('coolcode.catalogue.v1'), count,
  categories:z.array(z.object({id:slug,title:text,count})).min(1).max(500),
  tools:z.array(item).min(1).max(10000)
});

export function validate(value) {
  const data = format.parse(value);
  const groups = new Map(data.categories.map(c => [c.id,0]));
  const ids = new Set();
  for (const t of data.tools) {
    if (!groups.has(t.category) || ids.has(t.id)) throw Error('Unexpected catalogue ID');
    groups.set(t.category,groups.get(t.category)+1);
    ids.add(t.id);
  }
  if (data.count !== ids.size || groups.size !== data.categories.length ||
      data.categories.some(c => c.count !== groups.get(c.id))) throw Error('Inconsistent category counts');
  return data;
}

async function download(request) {
  const response = await request(URL_CATALOGUE, {
    credentials:'omit', redirect:'error', referrerPolicy:'no-referrer',
    headers:{Accept:'application/json'}, signal:AbortSignal.timeout(12000)
  });
  if (!response.ok || !/^application\/json(?:;|$)/i.test(response.headers.get('content-type') ?? '') ||
      !response.body || Number(response.headers.get('content-length')) > maxBytes)
    throw Error('Unexpected catalogue response');
  let bytes=0, raw='';
  const decoder = new TextDecoder('utf-8',{fatal:true});
  for await (const chunk of response.body) {
    bytes+=chunk.byteLength;
    if (bytes > maxBytes) throw Error('Catalogue too large');
    raw+=decoder.decode(chunk,{stream:true});
  }
  return JSON.parse(raw+decoder.decode());
}

// The only local-file input is the repository's own build in the test runner.
export function loader(request=fetch, now=Date.now) {
  let pending, cached, expires=0;
  return async () => {
    if (cached && now()<expires) return cached;
    if (!pending) {
      pending=download(request).then(value=>{
        cached=validate(value);
        expires=now()+15*60*1000;
        return cached;
      }).finally(()=>{pending=null;});
    }
    return pending;
  };
}

function normalize(s) {
  return s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu,' ').trim();
}

export function search(data, {query,category,access,offset=0,limit=8}) {
  const phrase=normalize(query);
  const terms=[...new Set(phrase.split(' '))];
  const scores=[];
  for (const tool of data.tools) {
    if ((category && tool.category!==category) || (access && tool.access!==access)) continue;
    const {tags,...summary}=tool;
    const title=normalize(tool.title), id=normalize(tool.id), desc=normalize(tool.description);
    const keywords=normalize(tags.join(' '));
    const fields=[id,title,desc,keywords];
    if (!terms.every(word => fields.some(f=>f.includes(word)))) continue;
    const score = (id===phrase || title===phrase ? 1000 : title.includes(phrase) ? 200 : 0) +
      terms.reduce((sum,s) => sum+(title.includes(s)?10:id.includes(s)?8:desc.includes(s)?4:1),0);
    scores.push({score,summary});
  }
  scores.sort((a,b)=>b.score-a.score || a.summary.id.localeCompare(b.summary.id,'en'));
  return {total:scores.length, offset, nextOffset:offset+limit<scores.length ? offset+limit : null,
    tools:scores.slice(offset,offset+limit).map(r=>r.summary)};
}
