// Search a shared static file locally. The visitor's words never enter the request.
(() => {
  const panel = document.querySelector("#discovery");
  const search = document.querySelector("#tool-search");
  if (!panel || !search) return;
  // Resolve before switching exhibits changes the document URL.
  const source = new URL(panel.dataset.index, document.baseURI);
  const groups = { visuals: "CoolCode Explorer", examples: "Worked examples", facts: "Facts", notes: "Field Notes", sites: "Community directory" };
  const clean = value => value.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  function node(tag, text) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    return item;
  }
  const jump = node("p");
  jump.id = "discovery-jump";
  jump.hidden = true;
  jump.setAttribute("role", "status");
  jump.setAttribute("data-no-print", "");
  document.querySelector("#directory-controls").after(jump);

  function links(rows) {
    const list = node("ul");
    for (const row of rows) {
      const item = node("li");
      const link = node("a", row.title);
      link.href = row.url;
      item.append(link, node("small", row.context));
      list.append(item);
    }
    return list;
  }

  let index, loading = false;
  function render() {
    const phrase = clean(search.value);
    panel.hidden = jump.hidden = true;
    panel.replaceChildren();
    jump.replaceChildren();
    if (!phrase) return;
    if (!index) {
      jump.hidden = false;
      jump.textContent = "Checking examples, visuals, facts and other pages…";
      if (!loading) load();
      return;
    }
    const words = phrase.split(" ");
    const grid = node("div");
    const counts = [];
    const visible = new Set([...document.querySelectorAll("#directory-results h3 a")]
      .map(link => link.getAttribute("href")));
    for (const [key, label] of Object.entries(groups)) {
      const matches = index[key].filter(row => !visible.has(row.url) && words.every(word => row.text.includes(word)))
        .sort((a, b) => Number(b.name.includes(phrase)) - Number(a.name.includes(phrase)));
      if (!matches.length) continue;
      counts.push(label + " (" + matches.length + ")");
      const group = node("section");
      group.append(node("h4", counts.at(-1)), links(matches.slice(0, 3)));
      if (matches.length > 3) {
        const more = node("details");
        more.append(node("summary", "Show " + (matches.length - 3) + " more"));
        more.addEventListener("toggle", () => {
          if (more.open && !more.querySelector("ul")) more.append(links(matches.slice(3)));
        });
        group.append(more);
      }
      grid.append(group);
    }
    if (!counts.length) return;
    const go = node("a", counts.join(" · "));
    go.href = "#discovery";
    jump.append("Also found in ", go);
    const back = node("a", "Back to search");
    back.href = "#directory-query";
    panel.tabIndex = -1;
    panel.append(node("h3", "Elsewhere on CoolCode"), grid, back);
    panel.hidden = jump.hidden = false;
  }

  async function load() {
    loading = true;
    try {
      const response = await fetch(source);
      if (!response.ok) throw new Error("Search index unavailable");
      const data = await response.json();
      index = Object.fromEntries(Object.keys(groups).map(key => [key,
        (data[key] || []).map(([title, url, context, description]) => ({
          title, url, context, name: clean(title), text: clean([title, context, description].join(" "))
        }))
      ]));
    } catch {
      jump.hidden = !clean(search.value);
      jump.textContent = "Couldn’t load other pages. Tool search still works.";
      return;
    } finally {
      loading = false;
    }
    render();
  }

  // A matching example can become a first-class result as filters or pages change.
  document.querySelector("#directory").addEventListener("coolcode:directory-results", render);
  render();
})();
