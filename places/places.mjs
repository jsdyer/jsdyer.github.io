import {$,node,link,fold,read} from '/assets/record-ui.mjs';
const home='2021A00055915001',city='2021A00055915002',canada='2021A000011124';
const examples=[['Langley Township',home],['Langley City',city],['Halifax','2021A00051209034'],['Toronto','2021A00053520005'],['Vancouver','2021A00055915022']];
const local={
  [home]:[['Langley Changes','Township development records','/langleychanges/'],['Main Street Census','Langley auto repair businesses','/mainstreetcensus/records/langley-auto-repair/']],
  '2021A00051209034':[['Halifax Time Lens','Historical views of Halifax','/halifaxtimelens/']],
  '2021A00053520005':[['Inspection Trail','Toronto inspection guide','/inspectiontrail/guides/toronto/'],['Event Radar','Toronto library programs','/eventradar/results/toronto-library-programs/']],
  '2021A00055915004':[['Inspection Trail','Surrey inspection guide','/inspectiontrail/guides/surrey/'],['School Compass','Surrey City Centre example','/schoolcompass/catchments/surrey-city-centre-library/']]
};
// Explicit subdivision IDs keep homonymous places out of a metro comparison.
const metros={[home]:'Vancouver',[city]:'Vancouver','2021A00055915004':'Vancouver',
  '2021A00055915022':'Vancouver','2021A00051209034':'Halifax','2021A00053520005':'Toronto'};
let data,entries,towns=[],markets=new Set(),broadbandReady=false;
const label=id=>[...data.places[id].slice(0,3)].filter(Boolean).join(' · ');
const metric=id=>data.metrics.findIndex(m=>m[0]===id);
const value=(id,k)=>data.places[id][6][metric(k)];
function formatted(id,k){
  const v=value(id,k),flag=data.flags?.[id]?.[k];
  return (Number.isFinite(v)?v.toLocaleString('en-CA'):'—')+(flag?' ['+flag+']':'');
}
function routes(id){
  const [full,level,region]=data.places[id],name=full.split(',')[0];
  const box=$('links');box.replaceChildren();
  function add(title,detail,path){
    const a=link(title+' →',path);a.append(node('small',detail));box.append(a);
  }
  add('Census Lens','Exact census geography · compare indicators',$('census').href);
  const points=towns.filter(([n,r])=>r===region&&fold(n)===fold(name));
  if(points.length===1 && level==='Census subdivision'){
    const [q,,lat,lon]=points[0];
    add('Broadband Atlas','Nearby grid cells around '+q+' ('+lat+', '+lon+'). A named point, independent of municipal boundaries.','/broadbandatlas/#'+new URLSearchParams({region,q,lat,lon}));
  }else add('Broadband Atlas',broadbandReady?'Choose a point in the atlas. No unique local match here.':'Choose a location in the coverage atlas.','/broadbandatlas/');
  const metro=level==='Census metropolitan area'?full:metros[id];
  const market=metro+', Census metropolitan area (CMA)';
  if(metro && markets.has(market))add('Housing Pulse',metro+' metro area · two-bedroom asking and paid rents','/housing-pulse/?'+new URLSearchParams({measure:'Average asking rent',unit:'Apartment - 2 bedrooms',market}));
  for(const args of local[id]||[])add(...args);
  if(region==='NS')add('Inspection Trail','Province-wide Nova Scotia guide','/inspectiontrail/guides/nova-scotia/');
  if(region==='BC')add('Housing transfers','Province-wide BC property transfers','/housing-pulse/bc-property-transfers/');
}
function render(update=true){
  const id=$('place').value,other=$('other').value;
  $('file').hidden=!id;
  if(!id){history.replaceState(null,'','/places/');return;}
  const [name,level,region,short,long,flags]=data.places[id];
  $('level').textContent=[level,region,id].filter(Boolean).join(' / ');
  $('name').textContent=name;
  $('facts').replaceChildren();
  for(const [k,title] of [['1','Residents in 2021'],['4','Private dwellings'],['7','Land area (km²)'],['40','Median age (years)']]){
    const tile=node('div');tile.append(node('strong',formatted(id,k)),node('small',title));$('facts').append(tile);
  }
  $('quality').textContent='Short / long form non-response (%) · '+[short??'—',long??'—'].join(' / ')+' · Profile flag '+(flags||'—');
  $('original').href='https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/details/page.cfm?Lang=E&DGUIDlist='+encodeURIComponent(id);
  const params=new URLSearchParams({left:id,right:other});
  $('census').href='/census-lens/?'+params;
  $('share').href='/places/?'+params;
  if(update)history.replaceState(null,'',$('share').href);
  routes(id);
  $('rulers').replaceChildren();
  for(const k of ['1','6','40','57','243']){
    const a=value(id,k),b=value(other,k),max=Math.max(a||0,b||0,1);
    const [,title,unit]=data.metrics[metric(k)];
    const row=node('div',undefined,'ruler'),line=node('div',undefined,'axis');
    for(const [v,cls] of [[a,'one'],[b,'two']])if(Number.isFinite(v)){
      const dot=node('i',undefined,cls);dot.style.left=100*v/max+'%';line.append(dot);
    }
    row.append(node('strong',title+' · '+unit),line,node('span','● '+name+' · '+formatted(id,k)),node('span','◆ '+data.places[other][0]+' · '+formatted(other,k)));
    $('rulers').append(row);
  }
}
function filter(preferred){
  const words=fold($('query').value).split(' ');
  const matches=entries.filter(x=>words.every(w=>x.key.includes(w)));
  $('place').replaceChildren(...matches.map(x=>new Option(x.label,x.id)));
  if(matches.some(x=>x.id===preferred))$('place').value=preferred;
  $('place').disabled=!matches.length;
  $('status').textContent=matches.length?matches.length.toLocaleString('en-CA')+' matching geographies. Check the selected boundary before comparing.':'No match. Try a shorter place name or a province abbreviation.';
  render();
}
async function start(){
  data=await read('/census-lens/data/edition.json');
  entries=Object.keys(data.places).map(id=>({id,label:label(id),key:fold(label(id)+' '+id+' '+(id===home?'Township of Langley':''))})).sort((a,b)=>a.label.localeCompare(b.label,'en-CA'));
  const params=new URLSearchParams(location.search);
  const valid=k=>Object.hasOwn(data.places,params.get(k));
  const first=valid('left')?params.get('left'):home;
  $('other').replaceChildren(...entries.map(x=>new Option(x.label,x.id)));
  $('other').value=valid('right')?params.get('right'):first===home?city:canada;
  $('query').value=data.places[first][0].split(',')[0];
  filter(first);
  if(params.has('left')&&!valid('left'))$('status').textContent='Unknown census ID. Showing Langley Township.';
  $('query').oninput=()=>filter($('place').value);
  $('place').onchange=$('other').onchange=()=>render();
  for(const [text,id] of examples){
    const b=node('button',text);
    b.onclick=()=>{$('query').value=data.places[id][0].split(',')[0];$('other').value=id===home?city:id===city?home:canada;filter(id);};
    $('examples').append(b);
  }
  read('/broadbandatlas/data/places.json').then(rows=>{towns=rows;broadbandReady=true;if($('place').value)routes($('place').value);}).catch(()=>{});
  read('/housing-pulse/data/edition.json').then(d=>{markets=new Set(Object.keys(d.series['Average asking rent']['Apartment - 2 bedrooms']));if($('place').value)routes($('place').value);}).catch(()=>{});
}
start().catch(()=>{$('status').textContent='The census edition could not load. Retry or open Census Lens directly.';});
