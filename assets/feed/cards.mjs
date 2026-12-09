import { labels, random, shuffle } from "./mix.mjs";
export function el(tag, text, cls) {
  const a = document.createElement(tag);
  if (text != null) a.textContent = text;
  if (cls) a.className = cls;
  return a;
}
export function button(text, fn, cls) {
  const a = el("button", text, cls);
  a.type = "button";
  a.onclick = fn;
  return a;
}
export function link(text, url, cls) {
  const a = el("a", text, cls),
    u = new URL(url, location.href);
  if (u.origin === location.origin || u.protocol === "https:") a.href = u.href;
  return a;
}
const fmt = (v) =>
  v == null
    ? "No reading"
    : Number(v).toLocaleString("en-CA", { maximumSignificantDigits: 7 });
function range(label, max, value, fn) {
  const slider = el("input");
  slider.type = "range";
  slider.min = 0;
  slider.max = max;
  slider.value = Math.max(0, Math.min(max, value));
  slider.setAttribute("aria-label", label);
  slider.oninput = () => {
    slider.setAttribute("aria-valuetext", fn(+slider.value));
  };
  slider.oninput();
  return slider;
}
function picture(r) {
  const box = el("figure"),
    a = link("", r.url),
    img = el("img");
  img.loading = "lazy";
  img.decoding = "async";
  img.referrerPolicy = "no-referrer";
  img.alt = r.alt || r.title;
  img.onerror = () => {
    a.replaceChildren(
      el("span", "Preview unavailable · Open the original →", "missing"),
    );
  };
  img.src = r.image;
  a.append(img);
  box.append(a);
  if (r.credit) box.append(el("figcaption", r.credit));
  if (r.credits?.length) {
    const cap = el("figcaption");
    for (const [text, url] of r.credits)
      cap.append(url ? link(text, url) : text);
    box.append(cap);
  }
  return box;
}
function evidence(r, state, signal) {
  const details = el("details", null, "factEvidence"),
    panel = el("div");
  panel.setAttribute("aria-live", "polite");
  details.append(
    el("summary", "Check the numbers and method (includes the answer)"),
    panel,
  );
  let loaded = false;
  details.ontoggle = async () => {
    state.evidence = details.open;
    if (!details.open || loaded || signal.aborted) return;
    loaded = true;
    panel.textContent = "Opening the evidence…";
    try {
      const proof = await get(r.proof, signal);
      if (signal.aborted) return;
      const list = el("dl");
      for (const row of proof.rows) {
        const name = el("dt");
        name.append(row.url ? link(row.label, row.url) : row.label);
        list.append(name, el("dd", row.value));
      }
      panel.replaceChildren(
        el("p", r.context, "edition"),
        list,
        el("p", proof.method),
        link("Check with " + r.publisher, r.source),
        el("br"),
        link("Open the data used for this question", proof.archive),
      );
    } catch {
      if (signal.aborted) return;
      loaded = false;
      panel.replaceChildren(
        "Couldn’t open this copy. ",
        link("Read the evidence on the facts page", r.links[0][1]),
        " or reopen this panel to retry.",
      );
    }
  };
  details.open = !!state.evidence;
  return details;
}
function quiz(r, state, signal) {
  const area = el("div", null, "quiz"),
    answers = el("div", null, "answers"),
    result = el("div", null, "result");
  const seed = [...r.id].reduce(
    (n, c) => Math.imul(n ^ c.charCodeAt(0), 16777619),
    2166136261,
  );
  const reveal = button("Show answer", () => show(""));
  const verdict = el("strong");
  verdict.setAttribute("role", "status");
  function show(pick) {
    state.pick = pick;
    reveal.hidden = true;
    result.hidden = false;
    const summary = area.querySelector(".factEvidence summary");
    if (summary) summary.textContent = "Check the numbers and method";
    verdict.textContent =
      (pick === r.answer ? "You got it. " : pick ? "The answer was " : "") +
      r.answer;
    for (const b of answers.children) {
      b.disabled = true;
      b.classList.toggle("right", b.value === r.answer);
      b.classList.toggle("wrong", b.value === pick && pick !== r.answer);
      b.textContent =
        (b.value === r.answer
          ? "✓ "
          : b.value === pick
            ? "Your choice · "
            : "") + b.value;
    }
  }
  for (const option of shuffle(r.options, random(seed))) {
    const b = button(option, () => show(option));
    b.value = option;
    answers.append(b);
  }
  result.append(el("p", r.text), el("small", r.context));
  result.hidden = true;
  area.append(answers, reveal, verdict, result);
  if (r.proof) area.append(evidence(r, state, signal));
  if (state.pick != null) show(state.pick);
  return area;
}
function clocks(state) {
  const area = el("div", null, "experiment clocks"),
    pair = el("div", null, "dials");
  const read = el("output"),
    note = el("p");
  function dial(label) {
    const face = el("div", null, "dial"),
      number = el("b"),
      box = el("div");
    face.append(number);
    box.append(face, el("strong", label));
    pair.append(box);
    return { face, number };
  }
  const earth = dial("Years on Earth"),
    ship = dial("Years on board");
  earth.number.textContent = "10";
  earth.face.style.setProperty("--elapsed", "100%");
  const slider = range(
    "Ship speed as a percentage of light speed",
    999,
    state.i ?? 866,
    (i) => {
      state.i = i;
      const years = 10 * Math.sqrt(1 - (i / 1000) ** 2),
        speed = fmt(i / 10) + "% of light speed";
      ship.number.textContent = years.toFixed(2);
      ship.face.style.setProperty("--elapsed", years * 10 + "%");
      read.textContent = speed;
      note.textContent =
        "Your watch feels ordinary on board. Over ten Earth years, it records " +
        years.toFixed(2) +
        " years at this speed.";
      return speed + ", " + years.toFixed(2) + " years on board";
    },
  );
  area.append(
    pair,
    el("small", "Change the ship’s speed"),
    read,
    slider,
    note,
    el(
      "small",
      "Special relativity model. The ship cruises at constant speed relative to Earth. We leave out gravity and acceleration. The ship’s time is ten years multiplied by √(1 − speed²/light speed²). ",
    ),
  );
  return area;
}
function lake(r, state) {
  const { pairs, dates, source, station } = r.values;
  const area = el("div", null, "experiment lake"),
    read = el("output"),
    go = link("See this depth in Lake Profiles", "/lakeprofiles/");
  const bars = dates.map((date) => {
    const row = el("div", null, "temp"),
      fill = el("span"),
      v = el("b");
    row.append(el("strong", date), v, fill);
    area.append(row);
    return { v, fill };
  });
  const max = Math.max(...pairs.flatMap((p) => p.temperature));
  const slider = range(
    "Depth below the surface",
    pairs.length - 1,
    state.i ?? 0,
    (i) => {
      state.i = i;
      const p = pairs[i];
      read.textContent = p.depth
        ? fmt(p.depth) + " m below the surface"
        : "At the surface";
      go.href =
        "/lakeprofiles/?" +
        new URLSearchParams({
          station,
          first: dates[0],
          second: dates[1],
          metric: "temperature",
          depth: p.depth,
        });
      bars.forEach(({ v, fill }, j) => {
        v.textContent = fmt(p.temperature[j]) + " °C";
        fill.style.width = (p.temperature[j] / max) * 100 + "%";
      });
      return (
        read.textContent +
        " · " +
        bars.map((b) => b.v.textContent).join(" and ")
      );
    },
  );
  area.append(
    read,
    slider,
    el(
      "small",
      "Slide down through Chocolate Lake in Halifax. These are two visits to the same station. The bars start at 0 °C.",
    ),
    go,
    " · ",
    link("Halifax LakeWatchers", source),
  );
  return area;
}
function broadband(r, state) {
  const area = el("div", null, "experiment broadband"),
    lights = el("div", null, "lights"),
    read = el("output"),
    ref = link("Survey", "/facts/");
  lights.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 100; i++) lights.append(el("i"));
  const slider = range(
    "Survey year",
    r.values.length - 1,
    state.i ?? 0,
    (i) => {
      state.i = i;
      const v = r.values[i];
      Array.from(lights.children).forEach((dot, j) =>
        dot.classList.toggle("lit", j < v.share),
      );
      read.textContent =
        v.year +
        " · " +
        v.share +
        "% of home Internet users aged " +
        v.age +
        "+ used high speed.";
      ref.href = v.original;
      ref.textContent = "Statistics Canada · " + v.page;
      return read.textContent;
    },
  );
  area.append(
    lights,
    read,
    slider,
    el(
      "small",
      "Each light stands for one in 100. Change the survey year and watch the age range too.",
    ),
    ref,
  );
  return area;
}
export async function get(url, signal) {
  const res = await fetch(url, { signal });
  if (!res.ok) throw Error("Unavailable");
  return res.json();
}
async function chart(host, r, state, go, signal) {
  const base = "/datadrawer/feed/" + r.slug;
  const d = await get(base + ".json", signal);
  if (signal.aborted) return;
  if (d.exhibit && d.slug === r.slug && d.exhibit === r.owner) {
    const { exhibit } = await import("/datadrawer/exhibits.mjs");
    if (signal.aborted) return;
    host.replaceChildren(el("small", d.range));
    await exhibit(host, d, r.group, signal, state.at, (value) => {
      state.at = value;
      go.href = r.url + "&at=" + encodeURIComponent(value);
    });
    return;
  }
  if (
    !d.points?.length ||
    d.slug !== r.slug ||
    d.pos?.length !== d.points.length
  )
    throw Error("Missing chart");
  const plot = el("div", null, "plot"),
    img = el("img"),
    dot = el("i"),
    read = el("output"),
    more = el("div", null, "chartLinks");
  img.alt = d.label + " · " + d.range;
  img.width = 540;
  img.height = 260;
  img.src = r.featured
    ? base + ".svg"
    : "data:image/svg+xml;charset=utf-8," + encodeURIComponent(d.svg);
  img.onerror = () =>
    plot.replaceChildren(link("Open the original graph", r.url, "missing"));
  plot.append(img, dot);
  let updateExtra;
  const selected = d.points.findIndex((p) => p[0] === (state.at || d.focus));
  const slider = range(
    "Read a date on " + r.title,
    d.points.length - 1,
    Math.max(0, selected),
    (i) => {
      const [t, ...values] = d.points[i];
      state.at = t;
      updateExtra?.(i);
      dot.style.left = d.pos[i][0] / 5.4 + "%";
      dot.style.top = d.pos[i][1] / 2.6 + "%";
      let date = r.group.rate === "year" ? t.slice(0, 4) : t;
      if (r.group.rate === "quarter")
        date = t.slice(0, 4) + " Q" + Math.ceil(Number(t.slice(5, 7)) / 3);
      if (["parkcounts", "fees"].includes(r.owner))
        date += "–" + String(+date + 1).slice(-2);
      if (r.group.preliminary?.includes(t)) date += " (preliminary)";
      read.textContent =
        date +
        " · " +
        values
          .map((v, j) => (d.legend[j] ? d.legend[j] + " " : "") + fmt(v))
          .join(" / ") +
        " · " +
        d.unit;
      go.href = r.url + "&at=" + encodeURIComponent(t);
      more.replaceChildren(
        link("Full chart and data", "/datadrawer/" + d.record),
      );
      if (d.documents?.[t])
        more.append(link("Document for this date", d.documents[t][0]));
      if (r.game)
        more.append(
          link("Guess the ending", "/datadrawer/?card=" + r.slug + "&guess=1"),
        );
      return read.textContent;
    },
  );
  const pick = (e) => {
    const rect = plot.getBoundingClientRect(),
      x = ((e.clientX - rect.left) * 540) / rect.width;
    slider.value = d.pos.reduce(
      (best, p, i) =>
        Math.abs(p[0] - x) < Math.abs(d.pos[best][0] - x) ? i : best,
      0,
    );
    slider.oninput();
  };
  plot.onclick = pick;
  plot.onpointermove = (e) => {
    if (e.pointerType === "mouse" && e.buttons === 1) pick(e);
  };
  const note = el("details");
  note.append(
    el("summary", "How to read this chart"),
    el("p", r.group.notes),
    el("small", r.group.credit),
  );
  if (r.group.licence)
    note.append(" · ", link(r.group.terms || "Terms", r.group.licence));
  host.replaceChildren(
    el("p", d.label + " · " + d.range, "sub"),
    plot,
    read,
    slider,
    el("p", d.fact),
    more,
  );
  if (d.note) host.append(el("p", d.note, "sub"));
  if (r.group.incomplete)
    host.append(
      el("strong", "Latest check incomplete. Earlier records are shown."),
    );
  host.append(note);
  // The same source proof and optional companion views serve both routes.
  // The chart, publisher and dated links work independently of this module.
  try {
    const { attach } = await import("/datadrawer/feed-card.mjs");
    if (signal.aborted) return;
    if (!document.querySelector("#drawerStyles")) {
      const css = el("link");
      css.id = "drawerStyles";
      css.rel = "stylesheet";
      css.href = "/datadrawer/companion-views.css";
      document.head.append(css);
    }
    const before = el("div"),
      beside = el("div"),
      after = el("div", null, "extra");
    plot.before(before);
    slider.after(beside);
    host.append(after);
    updateExtra = attach({
      card: { k: r.owner, id: r.series, group: r.group },
      data: d,
      beside,
      before,
      after,
      select: (i) => {
        slider.value = i;
        slider.oninput();
      },
    });
    updateExtra(+slider.value);
  } catch {
    /* A separately deployed chart archive can be temporarily unavailable. */
  }
}
function tool(r) {
  const div = el("div", null, "tool");
  if (!r.image) {
    const banner = el("div", null, "banner"),
      icon = el("span", null, "dir-mark");
    icon.dataset.toolId = r.owner;
    if (r.install) icon.dataset.finderKind = "install";
    banner.append(
      icon,
      el("b", r.install ? "Installable project" : "Try it in your browser"),
    );
    div.append(banner);
  }
  div.append(el("p", r.text));
  if (r.links?.length) {
    const cases = el("div", null, "cases");
    cases.append(el("strong", "Try a starting point"));
    for (const [label, url] of r.links.slice(0, 3))
      cases.append(link(label + " →", url));
    if (r.links.length > 3) {
      const more = el("details");
      more.append(el("summary", r.links.length - 3 + " more examples"));
      for (const [label, url] of r.links.slice(3))
        more.append(link(label, url));
      cases.append(more);
    }
    div.append(cases);
  }
  if (r.context || r.changed) {
    const details = el("details");
    details.append(el("summary", "About this tool"));
    if (r.context) details.append(el("p", r.context));
    if (r.changed)
      details.append(
        link("Recorded code change · " + r.changed, r.commit),
        " · ",
        link("Tool updates", "/updates/#" + r.owner),
      );
    div.append(details);
  }
  return div;
}
function dateText(date) {
  if (!date) return "";
  const t = new Date(date);
  return Number.isNaN(+t)
    ? date
    : t.toLocaleDateString("en-CA", {
        month: "short",
        day: "numeric",
        year: "numeric",
        timeZone: "UTC",
      }) +
        (date.includes("T")
          ? " · " + t.toISOString().slice(11, 16) + " UTC"
          : "");
}
export function render(host, r, state, actions, signal) {
  host.dataset.kind = r.kind;
  const cap = el("div", null, "cap"),
    heading = el("h2"),
    go = link(r.action + " →", r.url, "go");
  cap.append(
    button(labels[r.kind], () => actions.kind(r.kind), "type"),
    el("span", r.topic),
  );
  if (r.kind === "charts" && r.group.independent)
    cap.append(el("span", "Independent collection"));
  if (r.date) cap.append(el("time", dateText(r.date)));
  heading.append(link(r.title, r.kind === "facts" ? r.links[0][1] : r.url));
  const body = el("div", null, "body");
  const origin = [];
  if (r.source && r.kind !== "tools")
    origin.push(link("Source · " + r.publisher, r.source, "publisher"));
  if (r.kind === "space")
    origin.push(link("Dated entry at NASA", r.url, "publisher"));
  if (r.kind === "science")
    body.append(el("small", "Science Arcade demonstration"));
  if (r.label) body.append(el("small", r.label));
  if (r.image && !r.play) body.append(picture(r));
  if (r.kind === "facts") body.append(quiz(r, state, signal));
  else if (r.kind === "tools") body.append(tool(r));
  else if (r.kind === "charts") {
    body.append(el("p", "Opening chart…"));
    chart(body, r, state, go, signal).catch(() => {
      if (!signal.aborted)
        body.replaceChildren(
          el(
            "p",
            "The chart preview is unavailable. Try the linked Data Drawer record.",
          ),
        );
    });
  } else if (r.text) body.append(el("p", r.text));
  if (r.kind === "space" && !r.image)
    body.append(el("p", r.credit || "Open the dated entry at NASA."));
  if (r.play === "clocks") body.append(clocks(state));
  if (r.play === "lake") body.append(lake(r, state));
  if (r.play === "broadband") body.append(broadband(r, state));
  if (r.references?.length) {
    const refs = el("div", null, "readings");
    refs.append(el("strong", "Background reading"));
    for (const [name, url] of r.references) refs.append(link(name, url));
    body.append(refs);
  }
  if (r.example) {
    const box = el("div", null, "example");
    box.append(
      el("small", "A question from this project"),
      link(r.example[1], "/feed/?item=" + encodeURIComponent(r.example[0])),
    );
    body.append(box);
  }
  const links = el("div", null, "links");
  links.append(go);
  if (r.kind !== "tools")
    for (const [label, url] of r.links || []) links.append(link(label, url));
  if (r.kind === "tools" && r.source)
    links.append(link("Source code", r.source));
  const save = button("☆ Save", actions.save, "save");
  const share = el("a", "Share", "share");
  share.href = actions.url();
  share.onfocus = share.onpointerenter = () => {
    share.href = actions.url();
  };
  const message = el("span", null, "message");
  message.setAttribute("role", "status");
  share.onclick = async (e) => {
    share.href = actions.url();
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    try {
      await navigator.clipboard.writeText(share.href);
      message.textContent = "Link copied.";
    } catch {
      const input = el("input");
      input.value = share.href;
      input.readOnly = true;
      input.setAttribute("aria-label", "Card link");
      message.replaceChildren(input);
      input.select();
    }
  };
  const bar = el("div", null, "bar");
  bar.append(save, share, button("Next ↓", actions.next), message);
  host.replaceChildren(cap, heading, ...origin, body, links, bar);
}
