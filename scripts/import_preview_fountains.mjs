// Usage: node scripts/import_preview_fountains.mjs /path/to/lastrefill
import {readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const root = process.argv[2];
if (!root) throw new Error('Supply a reviewed Last Refill checkout');
const read = file => JSON.parse(readFileSync(resolve(root, 'web', file), 'utf8'));
const {analyze, distance, yearRound} = await import(pathToFileURL(resolve(root, 'web/route.mjs')));
const source = read('data.json'), route = source.route, dates = read('status.json').dates, edition = dates.fountains;
const stops = [], visits = {};
for (const radius of [50, 100, 250]) {
  const analysis = analyze([route], source, radius, 'all');
  if (analysis.sections.some(section => !section.covered)) throw new Error('Review the route coverage');
  visits[radius] = analysis.visits.filter(v => v.facility.kind === 'Fountain').map(v => {
    let index = stops.findIndex(s => s.id === v.facility.id);
    if (index === -1) {
      const f = v.facility;
      index = stops.length;
      stops.push({id:f.id, name:f.name, location:f.location, season:f.season, year:yearRound(f.season), xy:f.xy});
    }
    return [index, +v.at.toFixed(2), +v.offset.toFixed(2)];
  });
}
const start = route[0], finish = route.at(-1), latFactor = Math.cos(start[1] * Math.PI / 180);
const dx = (finish[0] - start[0]) * latFactor, dy = finish[1] - start[1], length = Math.hypot(dx, dy);
function oriented([lon,lat]) {
  const x = (lon - start[0]) * latFactor, y = lat - start[1];
  return [(x * dx + y * dy) / length, (x * dy - y * dx) / length];
}
const points = [...route, ...stops.map(s => s.xy)].map(oriented);
const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
const xMin = Math.min(...xs), yMin = Math.min(...ys);
const xSpan = Math.max(...xs) - xMin, ySpan = Math.max(...ys) - yMin;
const zoom = Math.min(445 / xSpan, 116 / ySpan);
function screen(point) {
  const [x,y] = oriented(point);
  return [+(250 + (x-xMin-xSpan/2)*zoom).toFixed(2), +(79 + (y-yMin-ySpan/2)*zoom).toFixed(2)];
}
let metres = 0;
const line = route.map((point,i) => {
  if(i) metres += distance(route[i-1],point);
  return [...screen(point), +metres.toFixed(2)];
});
for (const stop of stops) stop.xy = screen(stop.xy);
function pointAt(d) {
  const i = line.findIndex(p => p[2] >= d);
  if (i < 1) return i < 0 ? line.at(-1) : line[0];
  const a=line[i-1], b=line[i], f=(d-a[2])/(b[2]-a[2]);
  return [a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])].map(n=>+n.toFixed(2));
}
const defaultM = 800, next = visits[100].find(([i, at]) => at >= defaultM && stops[i].year);
if (!next) throw new Error('Review the initial position');
const [id,at,offset]=next, s=stops[id], hit=pointAt(at);
const circles=stops.map((s,i) => {
  const visible=visits[100].some(([k])=>i===k) && s.year;
  return '<circle data-ft-stop="'+i+'" cx="'+s.xy[0]+'" cy="'+s.xy[1]+'" r="'+(i===id?5:3.6)+'" class="'+(i===id?'ft-chosen':'ft-station')+'"'+(visible?'':' style="display:none"')+'/>';
}).join('');
const scene='<path id="ft-track" d="M'+line.map(([x,y])=>x+' '+y).join('L')+'" fill="none" stroke="#8bd2b9" stroke-width="3.4" stroke-linejoin="round" stroke-linecap="round"/>'+
  '<path id="ft-leg" d="M'+[pointAt(defaultM), ...line.filter(p=>p[2]>defaultM && p[2]<at), hit].map(([x,y])=>x+' '+y).join('L')+'" fill="none" stroke="#ffcf90" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" pointer-events="none"/>'+
  '<path id="ft-lead" d="M'+hit.slice(0,2).join(' ')+'L'+s.xy.join(' ')+'" stroke="#ffd499" stroke-dasharray="3 2" fill="none"/>'+circles+
  '<g id="ft-rider" transform="translate('+pointAt(defaultM).join(' ')+')"><circle r="17" fill="transparent"/><circle r="10.5" fill="#173a38" stroke="#ffcf90" stroke-width="1.5"/><path d="M-4 -5L6 0L-4 5L-2 0Z" fill="#ffcf90"/></g>'+
  '<g fill="#d2e1d7" font-size="14" font-family="system-ui"><text x="14" y="143">English Bay</text><text x="486" y="143" text-anchor="end">Second Beach</text></g>';
const path=new URL('../templates/v2-fountains.html',import.meta.url);
let html=readFileSync(path,'utf8');
const distanceText = n=>Math.round(n).toLocaleString('en-CA')+' m';
const remaining = distanceText(metres-defaultM);
const description = 'You are '+distanceText(defaultM)+' from English Bay. '+s.name+' is '+distanceText(at-defaultM)+' ahead and '+distanceText(offset)+' off the route.';
const proof = 'City fountain '+s.id+' lies closest to the route at '+distanceText(at)+' from English Bay. Subtract your '+distanceText(defaultM)+' to get '+distanceText(at-defaultM)+' ahead. Last Refill uses the City’s bikeway geometry ('+dates.bikeways+'). Divide the distance in kilometres by your speed and multiply by 60 for minutes.';
function minutes(m, speed) {
  if (Math.round(m) <= 0) return 'Here';
  return m * .06 / speed < 1 ? '&lt;1 min' : Math.round(m * .06 / speed)+' min';
}
const times = [['Walk',5],['Run',10],['Cycle',15],['You',6]].map(([label,speed]) =>
  '<tr data-speed="'+(label==='You'?'custom':speed)+'"><th scope="row">'+label+' <span>'+speed+' km/h</span></th><td>'+minutes(at-defaultM,speed)+'</td><td>'+minutes(metres-defaultM,speed)+'</td></tr>').join('');
for (const [tag,v] of Object.entries({scene,description,remaining,times,ahead:distanceText(at-defaultM),name:s.name,offset:distanceText(offset)+' off route · '+(s.season || 'season unlisted')+' ('+edition.slice(0,4)+' listing)',date:edition,proof})) {
  const safe=['scene','times'].includes(tag)?v:v.replaceAll('&','&amp;').replaceAll('<','&lt;');
  html=html.replace(new RegExp('(<!-- ft:'+tag+' -->)[\\s\\S]*?(<!-- /ft:'+tag+' -->)'),(_m,a,b)=>a+safe+b);
}
html=html.replace(/(<input id="ft-position" type="range" min="0" max=")[^"]+/, '$1'+Math.round(metres));
const base = 'https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/';
const links = {
  official:base+'drinking-fountains/records?'+new URLSearchParams({where:'mapid="'+s.id+'"',limit:'1'}),
  'route-source':base+'bikeways/records?'+new URLSearchParams({where:'object_id IN ('+source.bikewayIds.map(id=>'"'+id+'"').join(',')+')',select:'object_id,geom',limit:String(source.bikewayIds.length)})
};
for (const [id,url] of Object.entries(links)) {
  html=html.replace(new RegExp('(<a id="ft-'+id+'" href=")[^"]*'),(_,a)=>a+url.replaceAll('&','&amp;'));
}
const data=JSON.stringify({line,stops,visits,edition,bikewayDate:dates.bikeways}).replaceAll('<','\\u003c');
html=html.replace(/(<script type="application\/json" id="ft-data">)[\s\S]*?(<\/script>)/,(_m,a,b)=>a+data+b);
writeFileSync(path,html);
