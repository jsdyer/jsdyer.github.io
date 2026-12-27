(() => {
  const panel = document.getElementById("dd-maps");
  if (!panel) return;

  const selector = panel.querySelector("#dd-map-place");
  const slider = panel.querySelector("#dd-map-reveal");
  const stage = panel.querySelector("#dd-map-stage");
  const clue = panel.querySelector("#dd-map-clue");
  const link = panel.querySelector("#dd-map-record");
  const status = panel.querySelector("#dd-map-status");
  const years = ["1884", "1890"];
  const mapDirectory = new URL(".", panel.querySelector("#dd-map-early").src);
  let currentPlace = selector.value;
  let request = 0;

  function moveDivider() {
    const position = Number(slider.value);
    stage.style.setProperty("--map-split", position + "%");
    stage.dataset.edge = position === 0 ? "late" : position === 100 ? "early" : "split";
    const text = position === 0 ? "1890 map only" : position === 100 ? "1884 map only"
      : "1884 on the left, 1890 on the right, divider at " + position + " percent";
    slider.setAttribute("aria-valuetext", text);
  }

  async function choosePlace() {
    const choice = selector.selectedOptions[0];
    const revision = ++request;
    const slug = choice.value;
    status.hidden = true;
    if (slug === currentPlace) {
      stage.removeAttribute("aria-busy");
      return;
    }

    stage.setAttribute("aria-busy", "true");
    try {
      const pair = await Promise.all(years.map(async (year) => {
        const scan = new Image();
        scan.src = new URL(slug + "-" + year + ".webp", mapDirectory).href;
        await scan.decode();
        return scan.src;
      }));
      if (revision !== request) return;
      panel.querySelector("#dd-map-early").src = pair[0];
      panel.querySelector("#dd-map-late").src = pair[1];
      clue.textContent = choice.dataset.clue;
      link.href = "https://coolcode.ca/mapeditions/torontofireplates/results/" + slug + "/";
      link.textContent = "Toronto Fire Plates · plate " + choice.dataset.plate;
      [choice.dataset.earlyPage, choice.dataset.latePage].forEach((page, i) => {
        const scan = panel.querySelector("#dd-map-scan-" + years[i]);
        scan.hash = "page=" + page;
        scan.textContent = years[i] + " scan · PDF p. " + page;
      });
      currentPlace = slug;
    } catch {
      if (revision !== request) return;
      selector.value = currentPlace;
      status.textContent = "That map pair could not load. Select it again to retry.";
      status.hidden = false;
    } finally {
      if (revision === request) stage.removeAttribute("aria-busy");
    }
  }

  selector.disabled = false;
  slider.disabled = false;
  selector.addEventListener("change", choosePlace);
  slider.addEventListener("input", moveDivider);
  moveDivider();
})();
