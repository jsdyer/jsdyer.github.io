// Keep the credited local illustration until both the next image and its caption are ready.
const panel = document.getElementById("drawer-print");
function element(tag, text) {
  const e = document.createElement(tag);
  if (text) e.textContent = text;
  return e;
}
function link(text, path) {
  const a = element("a", text);
  a.href = path;
  return a;
}
async function start() {
  const button = document.getElementById("another-print"),
    picture = document.getElementById("drawer-picture"),
    open = document.getElementById("open-print");
  try {
    const res = await fetch("/datadrawer/feed/front.json", {
      credentials: "omit",
    });
    if (!res.ok) return;
    const cards = (await res.json()).filter(
      (r) =>
        /^[a-z0-9-]+$/.test(r.slug) &&
        [r.source, r.licence].every((u) => /^https:\/\//.test(u)) &&
        r.title &&
        r.label &&
        r.note,
    );
    if (!cards.length) return;
    let deck = [],
      last = "sunspots";
    async function turn() {
      button.disabled = true;
      if (!deck.length) {
        deck = cards.slice();
        for (let i = deck.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [deck[i], deck[j]] = [deck[j], deck[i]];
        }
        if (deck.length > 1 && deck.at(-1).slug === last)
          deck.unshift(deck.pop());
      }
      while (deck.length) {
        const r = deck.pop(),
          path = "/datadrawer/?card=" + r.slug,
          img = element("img");
        img.width = 540;
        img.height = 260;
        img.alt = r.label + ". " + r.fact;
        img.src = "/datadrawer/feed/" + r.slug + ".svg";
        try {
          await img.decode();
        } catch {
          continue;
        }
        const title = element("h3"),
          art = link("", path),
          credit = element("small");
        title.append(link(r.title, path));
        art.append(img);
        credit.append(
          link(r.publisher, r.source),
          " · ",
          link(r.terms, r.licence),
        );
        if (r.credit && r.credit !== r.publisher)
          credit.append(" · " + r.credit);
        picture.replaceChildren(
          element("small", r.topic + " · " + r.range),
          title,
          element("p", r.label),
          art,
          element("p", r.note),
          element("strong", r.fact),
          credit,
        );
        open.href = path;
        const play = document.getElementById("play-print");
        if (play) {
          play.hidden = !r.game;
          play.href = "/datadrawer/play/?mode=draw&card=" + r.slug;
        }
        last = r.slug;
        button.hidden = cards.length < 2;
        button.disabled = false;
        return;
      }
      button.disabled = false;
    }
    button.onclick = turn;
    await turn();
  } catch {
    /* The static chart, search, year comparison and game remain usable. */
  }
}
if (panel) {
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          observer.disconnect();
          start();
        }
      },
      { rootMargin: "450px" },
    );
    observer.observe(panel);
  } else start();
}
