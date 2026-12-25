// Shared by the local MCP server and the static catalogue explorer. Keep this module dependency-free.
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
