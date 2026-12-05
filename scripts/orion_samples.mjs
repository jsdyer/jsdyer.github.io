// Regenerate the fixed teaching example with a reviewed Sky Geometry checkout.
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const {equatorialToHorizontal}=await import(pathToFileURL(resolve(process.argv[2]||'../skygeometry','web/model.mjs')));
const data={ra:5+35/60+17.3/3600,dec:-(5+23/60+28/3600),step:6,sites:[
  {name:'Langley',province:'BC',latitude:49.105,longitude:-122.658,zone:'America/Vancouver',offset:-7},
  {name:'Halifax',province:'NS',latitude:44.649,longitude:-63.575,zone:'America/Halifax',offset:-4}
]};
for(const site of data.sites){
  const start=Date.UTC(2026,11,20,18-site.offset);
  site.start=new Date(start).toISOString();
  site.points=Array.from({length:12*60/data.step+1},(_,i)=>{
    const date=new Date(start+i*data.step*60000);
    const {altitude,azimuth}=equatorialToHorizontal({...site,date,ra:data.ra,dec:data.dec,epoch:'J2000',refraction:false});
    return [+altitude.toFixed(5),+azimuth.toFixed(5)];
  });
}
writeFileSync(new URL('../connections/orion/samples.json',import.meta.url),JSON.stringify(data,(key,value)=>value,2).replace(/\[\s*(-?[\d.]+),\s*([\d.]+)\s*\]/g,'[$1, $2]')+'\n');
