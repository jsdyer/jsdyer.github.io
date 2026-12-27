(() => {
  "use strict";
  const dir = document.getElementById("directory");
  const search = document.getElementById("tool-search");
  if (!dir || !search) return;

  const { topics, tools, experiences, kinds, trails = [] } = JSON.parse(dir.querySelector("#directory-data").textContent);
  const list = dir.querySelector("#directory-results");
  const status = dir.querySelector("#directory-status");
  const subject = dir.querySelector("#directory-topic");
  const letters = dir.querySelector("#directory-letters");
  const pager = dir.querySelector("#directory-pager");
  const more = dir.querySelector("#directory-more");
  const all = dir.querySelector("#directory-all");
  const reset = dir.querySelector("#directory-reset");
  const directorySearch = dir.querySelector("#directory-query");
  const modeButtons = [...dir.querySelectorAll("[data-mode]")];
  const activityPicks = dir.querySelector(".dir-picks");
  if (!experiences.length) dir.querySelector('[data-mode="experiences"]').hidden = true;
  // Keep the masthead usable from any part of this long page.
  const mast = search.closest(".mast");
  const hotkey = mast.querySelector("kbd");
  if (/Mac|iPhone|iPad/.test(navigator.platform)) hotkey.textContent = "⌘ K";
  hotkey.hidden = false;
  const menus = mast.querySelectorAll("details[name=home-nav]");
  function dismissMenus(event) {
    for (const menu of menus) {
      if (!menu.open || (menu.contains(event.target) && !event.target.closest("a"))) continue;
      menu.open = false;
    }
  }
  document.addEventListener("click", dismissMenus);
  document.addEventListener("focusin", event => {
    for (const menu of menus) if (menu.open && !menu.contains(event.target)) menu.open = false;
  });
  document.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.isComposing) return;
    if (event.key === "Escape") {
      for (const menu of menus) {
        if (!menu.open) continue;
        menu.open = false;
        menu.querySelector("summary").focus();
      }
    } else if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey &&
               event.key.toLowerCase() === "k" && !document.querySelector("dialog[open]")) {
      event.preventDefault();
      search.focus();
      search.select();
    }
  });

  const layouts = dir.querySelectorAll("[data-layout]");
  const clean = text => text.normalize("NFKD").replace(/\p{M}/gu,"").toLocaleLowerCase("en-CA")
    .replace(/[^\p{L}\p{N}]+/gu," ").trim();
  const byId = new Map(tools.map(tool => [tool.id, tool]));
  const routeFor = new Map(trails.flatMap(t => t.stops.map(id => [id, t])));
  const activities = experiences.map(row => {
    const parent = byId.get(row.parent);
    const trail = routeFor.get(row.id);
    return {...row, trail, url: row.href, browser: true, topic: parent?.topic || "media",
      task: row.intro, tags: ["experiences", kinds[row.kind], row.parent, parent?.name, trail?.name,
        row.id.replaceAll("-", "")].join(" ")};
  });
  const entries = [...tools, ...activities].map((tool, order) => {
    const name = clean(tool.name);
    const task = clean(tool.task);
    const terms = clean([tool.id, ...(tool.aliases || []), tool.tags, topics[tool.topic], tool.description, tool.intro,
      tool.install_name || "", tool.requires || "", ...(tool.examples || []).map(([title]) => title)].join(" "));
    return {tool, order, name, task, aliases: (tool.aliases || []).map(clean), id: clean(tool.id), haystack: [name, task, terms].join(" ")};
  });
  // Preserve the server's opening four. Interleave activities A–Z from there,
  // keeping their editorial order when browsing just the Experiences filter.
  const featured = list.childElementCount;
  const mixed = entries.slice(0, featured).concat(entries.slice(featured)
    .sort((a,b) => a.name.localeCompare(b.name, "en-CA")));
  const batch = 12;
  const byName = new Intl.Collator("en-CA", {sensitivity:"base", numeric:true});
  let mode = "all", layout = "cards", limit = featured;
  const label = tool => mode === "install" && tool.install_name || tool.name;

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  // Resolve saved IDs against this build. Retired items drop out automatically.
  function feature(settings) {
    if (!Array.isArray(settings?.tools) || !Array.isArray(settings.shortcuts)) return;
    const picks = document.getElementById("v2-picks");
    const shortcuts = document.querySelector(".new-exhibits");
    const tabs = new Map([...document.querySelectorAll("[data-desk-tab]")]
      .map(tab => [tab.dataset.deskTab, tab]));
    const links = [];
    for (const id of new Set(settings.shortcuts.slice(0,4))) {
      const tab = tabs.get(id);
      if (tab) links.push(link(tab.textContent, "/" + id + "/"));
    }
    // A saved pick should appear just once while it is also in the new group.
    const fresh = document.querySelector(".fresh-visuals");
    if (fresh) {
      for (const pick of fresh.querySelectorAll("a")) {
        pick.hidden = links.some(link => link.pathname === pick.pathname);
      }
      fresh.hidden = !fresh.querySelector("a:not([hidden])");
    }
    for (const pick of links) {
      if (pick.pathname === tabs.get(document.getElementById("visual-choice").value)?.pathname) {
        pick.setAttribute("aria-current", "page");
      }
    }
    shortcuts.replaceChildren(element("span", "Also try"), ...links);
    shortcuts.hidden = !links.length;
    const cards = [];
    for (const id of new Set(settings.tools.slice(0,4))) {
      const tool = tools.find(item => item.id === id && item.browser);
      if (!tool) continue;
      const card = link("", tool.url);
      card.append(element("small", topics[tool.topic]), element("strong", tool.name),
        element("span", tool.task || tool.intro));
      cards.push(card);
    }
    picks.querySelector(".v2-picks-grid").replaceChildren(...cards);
    picks.hidden = !cards.length;
  }
  window.addEventListener("coolcode:v2-settings", event => feature(event.detail));
  feature(window.coolCodeV2Settings);

  function link(text, url) {
    const anchor = element("a", text);
    anchor.href = url;
    return anchor;
  }
  function icon(tool, installView) {
    if (tool.kind) {
      const ns = "http://www.w3.org/2000/svg";
      const svg = document.createElementNS(ns, "svg");
      const use = document.createElementNS(ns, "use");
      svg.classList.add("dir-mark", "dir-activity");
      svg.setAttribute("viewBox", "0 0 32 32");
      use.setAttribute("href", "/assets/experience-marks.svg#" + tool.id);
      svg.append(use);
      return svg;
    }
    const mark = element("span", "", "dir-mark");
    if (installView) mark.dataset.finderKind = "install";
    else mark.dataset.toolId = tool.id;
    return mark;
  }
  function card({tool}, terms, shown) {
    const installView = mode === "install" || !tool.browser;
    const item = element("li", "", "dir-card");
    const category = element("span", topics[tool.topic], "dir-topic");
    if (installView) category.append(document.createTextNode(" · Install yourself"));
    if (tool.kind) category.prepend(element("span", "Experience", "dir-badge"), " ");
    const title = element("h3");
    const destination = link(installView && tool.install_name || tool.name, installView ? tool.install : tool.url);
    const mark = icon(tool, installView);
    mark.setAttribute("aria-hidden", "true");
    destination.prepend(mark);
    title.append(destination);
    const intro = installView && tool.install_name ? "Optional companion for " + tool.name + "." : tool.intro;
    item.append(category, title, element("p", intro));
    if (tool.kind) {
      const more = element("div", "", "dir-more");
      const parent = byId.get(tool.parent);
      if (parent) {
        const source = element("span", "From ");
        source.append(link(parent.name, parent.url));
        more.append(source);
      }
      if (tool.trail) more.append(link(tool.trail.name, "/explore/#trail-" + tool.trail.id));
      more.append(link(kinds[tool.kind] + " →", "/explore/#" + tool.kind));
      item.append(more);
      return item;
    }
    const stamp = (installView ? tool.updated?.slice(0, 1) : tool.updated || [])?.filter(Boolean).join(" · ");
    if (stamp) {
      const line = element("small", "", "update-line");
      line.append(link(stamp, "https://coolcode.ca/updates/#" + tool.id));
      item.append(line);
    }
    if (installView && tool.requires) item.append(element("small", tool.requires, "dir-requires"));
    if (!installView && terms.length && tool.examples) {
      const example = tool.examples.map(([label, url]) => ({label, url,
        hits: terms.filter(term => clean(label).includes(term)).length
      })).sort((a,b) => b.hits - a.hits)[0];
      if (example.hits && !shown.has(example.url)) {
        const detail = element("div", "", "dir-example");
        detail.append(link(example.label, example.url));
        item.append(detail);
      }
    }
    if (!installView && tool.install) {
      const install = element("div", "", "dir-example");
      install.append(link(tool.install_name ? "Install " + tool.install_name : "Installation guide", tool.install));
      item.append(install);
    }
    const code = link(" Source code", tool.code);
    code.className = "dir-code";
    code.setAttribute("aria-label", "Source code for " + tool.name);
    const symbol = element("span", "</>");
    symbol.setAttribute("aria-hidden", "true");
    code.prepend(symbol);
    item.append(code);
    const notes = element("details", "", "dir-notes");
    notes.append(element("summary", "About this tool"));
    const inputs = installView && tool.installedInputs || tool.inputs;
    for (const line of new Set([tool.description, inputs])) {
      if (line !== tool.intro) notes.append(element("p", line));
    }
    if (!installView) {
      for (const date of tool.dates || []) notes.append(element("small", date));
    }
    const links = element("div");
    links.append(link("Report a problem", tool.feedback));
    notes.append(links);
    item.append(notes);
    return item;
  }
  function render(appendFrom = 0) {
    const phrase = clean(search.value);
    const words = phrase ? phrase.split(" ") : [];
    const condensed = phrase.replaceAll(" ", "");
    const source = mode === "experiences" ? entries : mixed;
    const matches = source.filter(entry => {
      const t = entry.tool;
      return (!subject.value || t.topic === subject.value)
        && (mode !== "install" || t.install) && (mode !== "browser" || t.browser)
        && (mode !== "experiences" || t.kind)
        && words.every(w => entry.haystack.includes(w));
    });
    const compact = layout === "list";
    if (words.length && !compact) {
      const score = e => (e.name === phrase || e.id === condensed ? 100 : 0)
        + (e.aliases.includes(phrase) ? 60 : 0)
        + (e.name.includes(phrase) ? 25 : 0) + (e.task.includes(phrase) ? 12 : 0)
        // Prefer a complete term, e.g. Porter over importers, while keeping substring matches.
        + ((" " + e.task + " ").includes(" " + phrase + " ") ? 1 : 0)
        + words.reduce((sum,w) => sum + (e.name.includes(w) ? 3 : 0) + (e.task.includes(w) ? 2 : 0),0);
      matches.sort((a,b) => score(b) - score(a) || a.order - b.order);
    }
    const slice = compact ? matches.sort((a, b) => byName.compare(label(a.tool), label(b.tool)))
                          : matches.slice(0, limit);
    const jumps = new Map();
    list.classList.toggle("dir-compact", compact);
    letters.replaceChildren();
    if (compact) {
      list.replaceChildren(...slice.map(({tool}) => {
        const install = mode === "install" || !tool.browser;
        const name = label(tool);
        const row = element("li");
        const title = element("h3");
        title.append(link(name, install ? tool.install : tool.url));
        const hint = install ? "Install yourself" : tool.kind ? kinds[tool.kind] : tool.task;
        row.append(title, element("small", hint && hint !== name ? hint : topics[tool.topic]));
        const initial = clean(name).charAt(0).toUpperCase();
        const key = /^[A-Z]$/.test(initial) ? initial : "0–9";
        if (!jumps.has(key)) jumps.set(key, row);
        return row;
      }));
      for (const [key, target] of jumps) {
        const jump = element("button", key);
        jump.type = "button";
        jump.addEventListener("click", () => focusResult(target));
        letters.append(jump);
      }
    } else {
      const shown = new Set(slice.filter(e => e.tool.kind).map(e => new URL(e.tool.url, "https://coolcode.ca").href));
      const cards = slice.slice(appendFrom).map(e => card(e, words, shown));
      if (appendFrom) list.append(...cards);
      else list.replaceChildren(...cards);
    }
    letters.hidden = slice.length < 30 || jumps.size < 2;
    list.hidden = !matches.length;
    dir.querySelector("#directory-empty").hidden = Boolean(matches.length);
    const noun = mode === "experiences" ? "experience" : mode === "install" ? "installation" : "result";
    const count = matches.length.toLocaleString("en-CA") + " " + noun + (matches.length === 1 ? "" : "s");
    const remaining = matches.length - slice.length;
    status.textContent = remaining ? `Showing 1–${slice.length} of ${count}` : count;
    reset.hidden = !(search.value || subject.value || mode !== "all");
    if (activityPicks) activityPicks.hidden = !reset.hidden || compact;
    for (const button of modeButtons) button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    for (const button of layouts) button.setAttribute("aria-pressed", String(button.dataset.layout === layout));
    pager.hidden = !remaining && slice.length <= featured;
    more.hidden = !remaining;
    more.textContent = "Show " + Math.min(batch, remaining) + " more";
    all.hidden = !remaining;
    all.textContent = "List all " + matches.length + " A–Z";
    dir.dispatchEvent(new Event("coolcode:directory-results"));
  }

  function focusResult(row) {
    row.querySelector("h3 a").focus({preventScroll:true});
    row.scrollIntoView({block:"start"});
  }
  function refresh() {
    limit = featured;
    render();
  }
  for (const field of [search, directorySearch]) {
    field.addEventListener("input", () => {
      // A new site-wide query must not inherit a filter hidden further down.
      if (field === search) { subject.value=""; mode="all"; layout="cards"; }
      const otherField = field === search ? directorySearch : search;
      otherField.value = field.value;
      refresh();
    });
  }
  search.form?.addEventListener("submit", event => {
    event.preventDefault();
    subject.value=""; mode="all"; layout="cards"; refresh();
    dir.querySelector("#directory-heading").focus({preventScroll:true});
    dir.scrollIntoView({block:"start"});
  });
  subject.addEventListener("change", refresh);
  for (const button of modeButtons) button.addEventListener("click", () => {
    mode=button.dataset.mode; refresh();
  });
  reset.addEventListener("click", () => {
    search.value=""; directorySearch.value=""; subject.value=""; mode="all"; refresh(); directorySearch.focus();
  });
  for (const button of layouts) button.addEventListener("click", () => {
    layout = button.dataset.layout;
    refresh();
  });
  more.addEventListener("click", () => {
    const start = list.childElementCount;
    limit += batch;
    render(start);
    focusResult(list.children[start]);
  });
  all.addEventListener("click", () => {
    layout = "list";
    refresh();
    dir.querySelector('[data-layout="list"]').focus({preventScroll:true});
    dir.scrollIntoView({block:"start"});
  });
  render();
  dir.querySelector("#directory-controls").hidden = false;

  // Old homepage bookmarks used the category slug itself as the fragment.
  function openCategory() {
    const key = location.hash.slice(1);
    if (!Object.hasOwn(topics, key)) return;
    subject.value = key;
    search.value = directorySearch.value = "";
    mode = "browser";
    directorySearch.dispatchEvent(new Event("input"));
    dir.scrollIntoView({block:"start"});
  }
  addEventListener("hashchange", openCategory);
  openCategory();
})();
