// Report minutes and UTC dates independently. A daily chart cannot reconstruct
// a five-minute high. Only accept the collector's covered per-tool summaries.
import {modeOf} from "./traffic-filter.mjs";

export const minuteSorts=[
  ["activeMinutes","Most active minutes"],["minutePeak","Busiest minute"],
  ["fiveViews","Busiest five minutes"],["outsideFive","Outside busiest 5 min"]
];
export const minuteHeaders=["Active minutes","Peak minute views","Busiest five minutes (views)","Outside busiest 5 min (views)"];
export const minuteValues=row=>minuteSorts.map(([key])=>row[key]??null);
export const minuteNote="Active minutes have at least one filtered open. Peak minute and busiest five minutes show the highest counts in one minute and five consecutive minutes. Outside counts all opens except those five minutes. A dash means the minute history is incomplete.";

const positive=v=>Number.isSafeInteger(v)&&v>0;
export function dailyMinutes(metrics) {
  const rows=new Map();
  if(modeOf(metrics)!=="opens"||metrics.hours!==undefined||!positive(metrics.days)||
     metrics.days<2||metrics.days>7||!Array.isArray(metrics.minuteSummary)||!Array.isArray(metrics.tools))return rows;
  const totals=new Map(metrics.tools.map(row=>[row?.tool,row?.views]));
  const seen=new Set();
  for(const item of metrics.minuteSummary) {
    const {tool,active,peak,five}=item||{};
    if(typeof tool!=="string"||!tool||tool==="site")continue;
    if(seen.has(tool)){rows.delete(tool);continue;}
    seen.add(tool);
    const views=totals.get(tool);
    if(![views,active,peak,five].every(positive)||active>metrics.days*1440||
      peak>views-active+1||peak<Math.ceil(views/active)||five<peak||
      five>Math.min(5*peak,views-Math.max(0,active-5)))continue;
    rows.set(tool,{activeMinutes:active,minutePeak:peak,fiveViews:five,outsideFive:views-five});
  }
  return rows;
}

export function minuteLabels(row,sort) {
  const labels={
    activeMinutes:num=>num+" active min",minutePeak:num=>"Peak "+num+"/min",
    fiveViews:num=>num+" in 5 min",outsideFive:num=>num+" outside"
  };
  const keys=Object.keys(labels);
  if(keys.includes(sort))keys.sort((a,b)=>Number(b===sort)-Number(a===sort));
  return keys.map(key=>labels[key](row[key]==null?"—":row[key].toLocaleString("en-CA")));
}
