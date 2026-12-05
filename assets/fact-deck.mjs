export default function factDeck(rows, first = null) {
  // Each pass visits every subject that still has unseen cards. A subject
  // with a large archive gets the same chance to lead as a small collection.
  const all = new Set(rows);
  let remaining = new Set(all);
  let last = first;
  const visited = new Set();
  if (first) {
    remaining.delete(first);
    visited.add(first.topic);
  }
  const pick = items => items[Math.floor(Math.random() * items.length)];
  const draw = () => {
    if (!remaining.size) {
      remaining = new Set(all);
      visited.clear();
    }
    const groups = new Map();
    for (const item of remaining) {
      if (!groups.has(item.topic)) groups.set(item.topic, []);
      groups.get(item.topic).push(item);
    }
    let topics = [...groups.keys()].filter(topic => !visited.has(topic));
    if (!topics.length) {
      visited.clear();
      topics = [...groups.keys()];
    }
    if (topics.length > 1) topics = topics.filter(topic => topic !== last?.topic);
    const topic = pick(topics);
    const candidates = groups.get(topic);
    last = pick(candidates.length > 1 ? candidates.filter(item => item !== last) : candidates);
    remaining.delete(last);
    visited.add(topic);
    return last;
  };
  // Expand a running deck without resetting the subjects already seen.
  draw.add = row => {
    if (all.has(row)) return;
    all.add(row);
    remaining.add(row);
  };
  return draw;
}
