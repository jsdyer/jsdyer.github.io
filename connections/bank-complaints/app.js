(async () => {
  const root = document.getElementById("explorer"),
    el = (t, s) =>
      Object.assign(document.createElement(t), { textContent: s || "" }),
    link = (t, href) => Object.assign(el("a", t), { href }),
    num = (n) => n.toLocaleString("en-CA");
  async function read(url) {
    const r = await fetch(url);
    if (!r.ok) throw Error("Source unavailable");
    return r.json();
  }
  const [reports, cfg] = await Promise.all([
    read("/obsiledger/data/reports.json"),
    read("/obsiledger/data/settings.json"),
  ]);
  const params = new URLSearchParams(location.search);
  function picker(name, label, entries, initial) {
    const l = el("label", label + " "),
      s = el("select");
    s.id = name;
    s.style.maxWidth = "100%";
    for (const [k, v] of entries) s.add(new Option(v, k));
    if (entries.some(([k]) => k === initial)) s.value = initial;
    l.append(s);
    root.append(l, el("br"));
    return s;
  }
  const bank = picker(
    "bank",
    "Bank",
    Object.entries(cfg.filings).map(([n, [ticker]]) => [
      n,
      n + " (" + ticker + ")",
    ]),
    params.get("bank") || cfg.firm,
  );
  const year = picker(
    "year",
    "Report year",
    Object.keys(reports)
      .reverse()
      .map((y) => [y, y]),
    params.get("year"),
  );
  const grid = el("section");
  grid.className = "grid";
  root.append(grid);
  let serial = 0;
  async function show() {
    const id = ++serial,
      firm = bank.value,
      y = year.value,
      [symbol, cik] = cfg.filings[firm],
      ed = reports[y],
      row = ed.rows.find((r) => r[0] === firm);
    const url = new URL(location.href);
    url.search = new URLSearchParams({ bank: firm, year: y });
    history.replaceState(null, "", url);
    const a = el("article"),
      b = el("article");
    grid.replaceChildren(a, b);
    a.append(el("h2", "Bank complaints · " + y));
    if (row) {
      const pdf = ed.url + "#page=" + row[1];
      for (const [i, label] of [
        "complaints received",
        "cases opened",
        y === "2025" ? "closed cases" : "final recommendations",
        "resolved to complainant satisfaction",
      ].entries()) {
        const p = el("p");
        p.append(link(num(row[i + 2]) + " " + label, pdf));
        a.append(p);
      }
      a.append(
        el(
          "p",
          "These columns count separate activities. Cases can cross report years.",
        ),
      );
    } else
      a.append(
        el(
          "p",
          "No separate row for this bank. OBSI became the sole external complaints body for federally regulated banks in November 2024.",
        ),
      );
    a.append(
      link(
        "Compare in OBSI Ledger →",
        "/obsiledger/#" + new URLSearchParams({ firm, year: y }),
      ),
    );
    const detail = link(
      "Explore " + symbol + " in Filing Delta →",
      "/filingdelta/?cik=" + cik + "#workspace",
    );
    b.append(el("h2", symbol + " · consolidated accounts"), detail);
    const headline = firm + " · " + y;
    showComparison(headline, "Looking up the financial statements…");
    try {
      const base = "/filingdelta/data/",
        index = await read(base + "index.json");
      if (!/^history\/[\dTZ-]+\.json$/.test(index.latest))
        throw Error("Unknown capture");
      const [snap, model] = await Promise.all([
        read(base + index.latest),
        import("/filingdelta/model.mjs"),
      ]);
      const entry = snap.companies.find((c) => c.cik === cik);
      if (!entry || !/^[a-f0-9]{64}$/.test(entry.digest))
        throw Error("Missing issuer");
      const res = await fetch(base + "companies/" + entry.digest + ".bin");
      if (!res.ok) throw Error("Missing facts");
      const record = await new Response(
        res.body.pipeThrough(new DecompressionStream("gzip")),
      ).json();
      if (id !== serial) return;
      if (record.cik !== cik) throw Error("Issuer changed");
      detail.href =
        "/filingdelta/?" +
        new URLSearchParams({ cik, capture: index.latest.slice(8, -5) }) +
        "#workspace";
      b.append(
        el(
          "p",
          entry.displayName +
            " · SEC " +
            cik +
            " · collected " +
            snap.capturedAt.slice(0, 10),
        ),
      );
      for (const [tag, label, start] of [
        ["Assets", "Assets", null],
        ["ProfitLoss", "Profit or loss", +y - 1 + "-11-01"],
      ]) {
        const metric = record.metrics.find((m) => m.id === "ifrs-full:" + tag);
        const hit = model
          .periodsFor(metric, "CAD")
          .find((p) => p.start === start && p.end === y + "-10-31");
        const p = el(
          "p",
          label + " · " + (start ? start + " to " : "") + y + "-10-31",
        );
        if (Number.isFinite(hit?.value) && model.safeSourceURL(hit.last.url))
          p.append(
            el("br"),
            link("CAD " + num(hit.value), hit.last.url),
            el("br"),
            el(
              "small",
              hit.last.form +
                " filed " +
                hit.last.filed +
                (hit.changed ? " · amounts differ across filings" : ""),
            ),
          );
        else p.append(el("br"), "No unambiguous figure for this period.");
        b.append(p);
      }
      showComparison(
        headline,
        row
          ? num(row[3]) +
              " cases opened. The financial figures cover the consolidated issuer."
          : "No OBSI row. The issuer can still have financial statements.",
      );
    } catch (e) {
      if (id === serial)
        showComparison(
          headline,
          "Financial figures could not be loaded. Open Filing Delta directly.",
        );
    }
  }
  bank.onchange = year.onchange = show;
  await show();
})().catch(() =>
  showComparison("The comparison could not load. Open either tool above."),
);
