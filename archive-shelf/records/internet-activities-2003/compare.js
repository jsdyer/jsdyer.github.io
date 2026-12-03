"use strict";

const source = document.querySelector("#survey-activities");
const areas = Array.from(source.tHead.rows[0].cells).slice(1);
const first = document.querySelector("#first-area");
const second = document.querySelector("#second-area");
const result = document.querySelector("#compared-activities");
const url = new URL(window.location.href);
// The same bookmark locates the published table row without scripts and the two-area row with scripts.
const rowAnchors = new Map();
for (const row of source.tBodies[0].rows) {
  if (!row.id) continue;
  rowAnchors.set(row, row.id);
  row.removeAttribute("id");
}

for (const header of areas) {
  for (const select of [first, second]) {
    select.add(new Option(header.textContent, header.dataset.area));
  }
}

function restoreSelection(select, parameter, fallback) {
  const code = url.searchParams.get(parameter);
  select.value = areas.some(area => area.dataset.area === code) ? code : fallback;
}

function updateComparison() {
  const left = areas[first.selectedIndex];
  const right = areas[second.selectedIndex];
  result.tHead.rows[0].cells[1].textContent = left.textContent;
  result.tHead.rows[0].cells[2].textContent = right.textContent;
  result.caption.textContent = left.textContent + " and " + right.textContent + " · Share of internet users, 2003";
  const body = result.tBodies[0];
  body.replaceChildren();
  for (const sourceRow of source.tBodies[0].rows) {
    const row = body.insertRow();
    if (rowAnchors.has(sourceRow)) row.id = rowAnchors.get(sourceRow);
    row.append(sourceRow.cells[0].cloneNode(true));
    const leftCell = sourceRow.cells[left.cellIndex];
    const rightCell = sourceRow.cells[right.cellIndex];
    row.append(leftCell.cloneNode(true), rightCell.cloneNode(true));
    const difference = parseFloat(leftCell.textContent) - parseFloat(rightCell.textContent);
    row.insertCell().textContent = (difference > 0 ? "+" : "") + difference.toFixed(1);
  }
}

function saveSelection() {
  updateComparison();
  url.searchParams.set("area", first.value);
  url.searchParams.set("compare", second.value);
  url.hash = window.location.hash;
  history.replaceState(null, "", url);
}

restoreSelection(first, "area", "nt");
restoreSelection(second, "compare", "ca");
updateComparison();
first.addEventListener("change", saveSelection);
second.addEventListener("change", saveSelection);
document.querySelector("#comparison").hidden = false;
document.querySelector("#all-areas").open = location.hash === "#all-areas";
