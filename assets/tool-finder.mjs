// Local search only. Rows are [href, title, group, aliases, tags, supporting words, kind, owner?].
const clean = text => text.normalize('NFKD').toLowerCase().replace(/\p{M}/gu, '')
  .replace(/\b([a-z])-([a-z]{2,})\b/g, '$1$2').replace(/[’']s\b/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
const compact = text => text.replaceAll(' ', '');
const filler = new Set('the a an and or of to for by is are in on at as it its that this with from your you can how what which where when who do does did much find show me about'.split(' '));

// One insertion, deletion, substitution or adjacent swap. Never autocorrect
// numbers, short acronyms or individual letters in a multi-word query.
function typo(a, b) {
  if (a.length < 4 || b.length < 4 || Math.abs(a.length - b.length) > 1 ||
      /\d/.test(a) || /\d/.test(b)) return false;
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.length !== b.length) {
    return a.length > b.length ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
  }
  return a.slice(i + 1) === b.slice(i + 1) ||
    (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}

export default function makeFinder(index) {
  const rows = index.map(([href, title, group, aliases = [], tags = '', details = '', kind, owner]) => {
    const names = [title, ...aliases].map(clean);
    const keys = names.map(compact);
    const tokens = new Map();
    function include(text, weight) {
      for (const word of text.split(' ')) {
        if (word && !tokens.has(word)) tokens.set(word, weight);
      }
    }
    include(names[0], 60);
    include(names.slice(1).join(' '), 53);
    include(tags, 40);
    include(clean(href.replace(/\.html\b/g, '').replace(/[?#].*$/, '')), 32);
    include(clean(group), 25);
    include(details, 18);
    return {result:{href, title, group, kind, owner}, keys, names, tokens, tool:group === 'Tool'};
  });

  // A qualifier like “TorIX” can accompany “fees” on a child page even
  // when the headline spells out Toronto. Never match on parent alone.
  const owners = new Map(rows.filter(r => r.tool).map(r => [r.result.href, r.tokens]));
  for (const row of rows) row.parent = owners.get('/' + row.result.href.split('/')[1] + '/');

  function rank(row, phrase, joined, terms) {
    if (row.keys[0] === joined) return 1000 + Number(row.tool);
    if (row.keys.includes(joined)) return row.tool ? 1000 : 900;
    if (row.tool && row.keys.some(key => typo(joined, key))) return 85;
    const prefix = row.keys.some(key => key.startsWith(joined));
    let total = 0;
    let mistakes = 0;
    let inherited = 0;
    for (const term of terms) {
      let best = row.tokens.get(term) || 0;
      let correction = 0;
      for (const [word, weight] of row.tokens) {
        if (weight <= best) break; // Fields were inserted in decreasing priority.
        if (word.startsWith(term)) best = Math.max(best, weight - 7);
        else if (!best && !mistakes && weight >= 32 && typo(term, word)) {
          correction = Math.max(correction, weight - 18);
        }
      }
      if (!best && terms.length > 1 && row.parent?.get(term) >= 53) {
        best = 24;
        inherited++;
      }
      if (!best && correction) mistakes++;
      if (!best && !correction) return prefix ? 65 : 0;
      total += best || correction;
    }
    if (inherited === terms.length) return 0;
    const phraseHit = row.names.some(name => (' ' + name + ' ').includes(' ' + phrase + ' '));
    return total / terms.length + (row.tool ? 5 : 0) + (prefix ? 18 : 0) +
      (phraseHit ? 8 : 0) - mistakes * 22;
  }

  return (query, limit = 7, toolsFirst = false) => {
    const phrase = clean(query.slice(0, 160));
    const joined = compact(phrase);
    if (!joined.length || limit <= 0) return [];
    const terms = [...new Set(phrase.split(' ').filter(t => !filler.has(t)))];
    if (!terms.length) terms.push(phrase);
    const hits = [];
    for (const row of rows) {
      let score = rank(row, phrase, joined, terms);
      // At the homepage, an exact tool alias (e.g. "grocery prices") should
      // win a tie with equally named facts or exhibits. Leave other pages alone.
      if (toolsFirst && row.tool && row.keys.includes(joined)) score++;
      if (score > 0) hits.push({score, result:row.result});
    }
    hits.sort((a, b) => b.score - a.score || a.result.title.length - b.result.title.length);
    return hits.slice(0, limit).map(hit => hit.result);
  };
}
