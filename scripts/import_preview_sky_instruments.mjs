// Refresh the two compact datasets using the models in reviewed tool checkouts.
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { gunzipSync } from 'node:zlib';

const [moonDir, compassDir] = process.argv.slice(2);
if (!moonDir || !compassDir) throw Error('Pass an Otherworld Names checkout and a Magnetic North checkout.');
const read = async (root, name) => readFile(resolve(root, 'web', name));
const compressed = async (root, name) => JSON.parse(gunzipSync(await read(root, name)));
const loadModel = (root, path) => import(pathToFileURL(resolve(root, 'web', path)).href);

async function save(panel, id, data) {
  const path = new URL('../templates/v2-' + panel + '.html', import.meta.url);
  const template = await readFile(path, 'utf8');
  const marker = new RegExp('(<script type="application/json" id="' + id + '">)[\\s\\S]*?(</script>)');
  if (!marker.test(template)) throw Error('Missing data element ' + id);
  const json = JSON.stringify(data).replaceAll('<', '\\u003c');
  await writeFile(path, template.replace(marker, (_, open, close) => open + json + close));
}

const lunar = await loadModel(moonDir, 'crater-light/model.mjs');
const ephemeris = await compressed(moonDir, 'data/crater-light.json.gz');
const gazetteer = await compressed(moonDir, 'data/gazetteer.json.gz');
const evenings = ephemeris.sites.langley.evenings;
const days = Object.keys(evenings).sort().filter(day => day >= '2024-03-18' && day <= '2024-03-31');
if (days.length !== 14) throw Error('Incomplete historical evenings');
const craters = {};
for (const id of [1296, 4757, 6163]) {
  const feature = gazetteer.bodies.Moon.features.find(row => row.id === id);
  if (!feature) throw Error('Missing crater ' + id);
  const sun = days.map(day => {
    const row = lunar.inspectEvening(feature, evenings[day]).find(r => r.time === '21:00');
    if (!Number.isFinite(row?.sun)) throw Error('Missing solar elevation on ' + day);
    return Number(row.sun.toFixed(6));
  });
  craters[id] = {name: feature.name, sun};
}
await save('moonshadow', 'ms-data', {days, craters});

const magnetic = await loadModel(compassDir, 'model.mjs');
const coeff = magnetic.parseCoefficients((await read(compassDir, 'data/WMM.COF')).toString());
const config = JSON.parse(await read(compassDir, 'config.json'));
const declinations = {};
for (const key of ['langley','halifax']) {
  const place = config.presets.find(p => p.id === key);
  const inputs = {latitude: place.latitude, longitude: place.longitude, altitudeMetres: 0, date: '2026-11-28'};
  declinations[key] = Number(magnetic.calculate(coeff, inputs).declination.toFixed(6));
}
await save('compass', 'cc-field-data', declinations);
