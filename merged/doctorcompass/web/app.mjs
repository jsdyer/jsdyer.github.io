import {
  $,
  num,
  norm,
  params,
  state,
  el,
  cls,
  link,
  btn,
  opt,
  bar,
  data,
  fail,
  save,
  table,
  today,
} from "./ui.mjs";
import * as M from "./model.mjs";

data("config.json")
  .then(({ regions, reviewed }) => {
    let p = params(),
      a = $("region"),
      b = $("other"),
      g = $("goal"),
      url = (s) => "https://" + s,
      lines = [];
    for (let r of regions) {
      for (let sel of [a, b]) opt(sel, r.code, r.name);
      $("all").append(
        el(
          "p",
          el("strong", r.name + " · "),
          link(r.care, url(r.url)),
          " · ",
          link(r.register, url(r.directory)),
        ),
      );
    }
    if (regions.some((r) => r.code === p.get("region")))
      a.value = p.get("region");
    b.value = p.get("other") || "";
    g.value = p.get("goal") === "check" ? "check" : "care";
    function draw() {
      state({ region: a.value, other: b.value, goal: g.value });
      let check = g.value === "check";
      lines = [];
      $("cards").replaceChildren();
      $("fallback").hidden = true;
      $("copy").textContent = "Copy questions and official links";
      for (let r of M.selected(regions, a.value, b.value)) {
        let d = el("article", cls("span", "tag", r.code), el("h2", r.name)),
          care = el(
            "div",
            el("h3", "Find ongoing care"),
            el("p", r.note),
            cls("p", "out", link(r.care, url(r.url))),
          ),
          verify = el(
            "div",
            el("h3", "Check registration"),
            el(
              "p",
              "Match the full name and registration number. Review the current status and any conditions. If a public lookup is unavailable, contact the licensing office.",
            ),
            cls("p", "out", link(r.register, url(r.directory))),
          );
        d.append(...(check ? [verify, care] : [care, verify]));
        $("cards").append(d);
        lines.push(
          r.name,
          r.care + " " + url(r.url),
          r.register + " " + url(r.directory),
        );
      }
      let qs = M.questions[g.value];
      lines.push(...qs);
      $("checklist").replaceChildren(
        ...qs.map((q) => {
          let i = el("input");
          i.type = "checkbox";
          return el("label", i, " " + q);
        }),
      );
      function count() {
        $("progress").textContent =
          document.querySelectorAll("#checklist :checked").length +
          " of " +
          qs.length +
          " checked";
      }
      $("checklist").onchange = count;
      count();
    }
    a.onchange = b.onchange = g.onchange = draw;
    $("copy").onclick = async () => {
      let text = lines.join("\n");
      try {
        await navigator.clipboard.writeText(text);
        $("copy").textContent = "Copied";
      } catch {
        $("fallback").hidden = false;
        $("fallback").value = text;
        $("fallback").select();
      }
    };
    $("print").onclick = () => window.print();
    $("review").textContent =
      "Guide reviewed " +
      reviewed +
      " · " +
      regions.length +
      " provincial and territorial routes. Links open the provider or regulator website.";
    draw();
    document.body.id = "ready";
  })
  .catch(fail);
