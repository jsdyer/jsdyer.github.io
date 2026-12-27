(() => {
  "use strict";
  const dir = document.getElementById("directory");
  const search = document.getElementById("tool-search");
  if (!dir || !search) return;

  const { topics, tools } = JSON.parse(dir.querySelector("#directory-data").textContent);
  const list = dir.querySelector("#directory-results");
  const status = dir.querySelector("#directory-status");
  const subject = dir.querySelector("#directory-topic");
  const pageSelect = dir.querySelector("#directory-page");
  const pager = dir.querySelector("#directory-pager");
  const previous = dir.querySelector("#directory-prev");
  const next = dir.querySelector("#directory-next");
  const reset = dir.querySelector("#directory-reset");
  const directorySearch = dir.querySelector("#directory-query");
  const modeButtons = [...dir.querySelectorAll("[data-mode]")];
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

  const size = dir.querySelector("#directory-size");
  const clean = text => text.normalize("NFKD").replace(/\p{M}/gu,"").toLocaleLowerCase("en-CA")
    .replace(/[^\p{L}\p{N}]+/gu," ").trim();
  const entries = tools.map((tool, order) => {
    const name = clean(tool.name);
    const task = clean(tool.task);
    const terms = clean([tool.id, ...(tool.aliases || []), tool.tags, topics[tool.topic], tool.description, tool.intro,
      tool.install_name || "", tool.requires || "", ...(tool.examples || []).map(([title]) => title)].join(" "));
    return {tool, order, name, task, aliases: (tool.aliases || []).map(clean), id: clean(tool.id), haystack: [name, task, terms].join(" ")};
  });
  let mode = "all", page = 1;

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
  function card({tool}, terms) {
    const installView = mode === "install" || !tool.browser;
    const item = element("li", "", "dir-card");
    const category = element("span", topics[tool.topic], "dir-topic");
    if (installView) category.append(document.createTextNode(" · Install yourself"));
    const title = element("h3");
    const destination = link(installView && tool.install_name || tool.name, installView ? tool.install : tool.url);
    const mark = element("span", "", "dir-mark");
    mark.setAttribute("aria-hidden", "true");
    if (installView) mark.dataset.finderKind = "install";
    else mark.dataset.toolId = tool.id;
    destination.prepend(mark);
    title.append(destination);
    const intro = installView && tool.install_name ? "Optional companion for " + tool.name + "." : tool.intro;
    item.append(category, title, element("p", intro));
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
      if (example.hits) {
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
  function render() {
    const phrase = clean(search.value);
    const words = phrase ? phrase.split(" ") : [];
    const condensed = phrase.replaceAll(" ", "");
    const matches = entries.filter(entry => {
      const t = entry.tool;
      return (!subject.value || t.topic === subject.value)
        && (mode !== "install" || t.install) && (mode !== "browser" || t.browser)
        && words.every(w => entry.haystack.includes(w));
    });
    if (words.length) {
      const score = e => (e.name === phrase || e.id === condensed ? 100 : 0)
        + (e.aliases.includes(phrase) ? 60 : 0)
        + (e.name.includes(phrase) ? 25 : 0) + (e.task.includes(phrase) ? 12 : 0)
        // Prefer a complete term, e.g. Porter over importers, while keeping substring matches.
        + ((" " + e.task + " ").includes(" " + phrase + " ") ? 1 : 0)
        + words.reduce((sum,w) => sum + (e.name.includes(w) ? 3 : 0) + (e.task.includes(w) ? 2 : 0),0);
      matches.sort((a,b) => score(b) - score(a) || a.order - b.order);
    }
    const pageSize = Number(size.value);
    const pages = Math.ceil(matches.length / pageSize);
    page = Math.min(Math.max(1, page), Math.max(1, pages));
    const start = (page-1) * pageSize;
    list.replaceChildren(...matches.slice(start,start+pageSize).map(e => card(e, words)));
    list.hidden = !matches.length;
    dir.querySelector("#directory-empty").hidden = Boolean(matches.length);
    const count = matches.length.toLocaleString("en-CA");
    status.textContent = matches.length
      ? `Showing ${start+1}–${Math.min(start+pageSize,matches.length)} of ${count} ${matches.length===1?"tool":"tools"}`
      : "0 tools";
    reset.hidden = !(search.value || subject.value || mode !== "all");
    for (const button of modeButtons) button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    pager.hidden = pages < 2;
    previous.disabled = page === 1;
    next.disabled = page === pages || !pages;
    if (pageSelect.length !== pages) {
      pageSelect.replaceChildren(...Array.from({length:pages},(_,i) => new Option(String(i+1),String(i+1))));
    }
    pageSelect.value = String(page);
    dir.querySelector("#directory-total-pages").textContent = "of " + pages;
  }

  for (const field of [search, directorySearch]) {
    field.addEventListener("input", () => {
      // A new site-wide query must not inherit a filter hidden further down.
      if (field === search) { subject.value=""; mode="all"; }
      const otherField = field === search ? directorySearch : search;
      otherField.value = field.value;
      page = 1;
      render();
    });
  }
  search.form?.addEventListener("submit", event => {
    event.preventDefault();
    subject.value=""; mode="all"; page=1; render();
    dir.querySelector("#directory-heading").focus({preventScroll:true});
    dir.scrollIntoView({block:"start"});
  });
  subject.addEventListener("change", () => { page=1; render(); });
  for (const button of modeButtons) button.addEventListener("click", () => {
    mode=button.dataset.mode; page=1; render();
  });
  reset.addEventListener("click", () => {
    search.value=""; directorySearch.value=""; subject.value=""; page=1; mode="all"; render(); directorySearch.focus();
  });
  size.addEventListener("change", () => { page=1; render(); });
  function turn(number) {
    page=number;
    render();
    list.focus({preventScroll:true});
    list.scrollIntoView({block:"start"});
  }
  previous.addEventListener("click", () => turn(page-1));
  next.addEventListener("click", () => turn(page+1));
  pageSelect.addEventListener("change", () => turn(Number(pageSelect.value)));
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
