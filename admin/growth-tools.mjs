// Aggregate sealed UTC dates only. Daily counts are additive across sections.
// Treat an absent tool on a reported day as inactive, never fill in a missing day.
import {productRows, matchesName, sum} from './traffic-sections.mjs';
import {recentGrowth,withoutMine,ownerCounts,growthRules,distributedCount} from './growth-model.mjs';

const dayMs=86400000;
const date=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) && Number.isFinite(Date.parse(s)) &&
  new Date(s).toISOString().slice(0,10)===s;
const count=n=>Number.isSafeInteger(n) && n>=0;
function check(ok){
  if(!ok)throw Error('The tool comparison did not validate.');
}

export function comparisonDates(rows){
  // After a rule change the newest complete pair may end before yesterday.
  const closed=rows.filter(r=>!r.current);
  for(let end=closed.length;end>=2;end--){
    const pair=recentGrowth(closed.slice(Math.max(0,end-14),end),'kept');
    if(pair)return {days:pair.size*2,through:pair.later.end};
  }
  return null;
}

function aggregate(items,measured,rule){
  const opens=sum(items,'opens'),held=sum(items,'held'),kept=sum(items,'kept');
  const distributed=(items.length || rule==='distributed') && items.every(r=>r.distributed!=null)
    ?sum(items,'distributed'):null;
  const actionOpens=sum(items,'actionOpens'),actions=sum(items,'keptActions');
  const mine=items.some(r=>r.mine)?ownerCounts(items):null;
  // A late action can fall on a date with no covered open. Do not clamp it.
  const known=measured && (actionOpens>0 || actions>0 || mine?.actions>0) &&
    items.every(r=>r.keptActions!=null || !r.actionOpens);
  return {opens,kept,held,distributed,rule,actionOpens,keptActions:known?actions:null,mine};
}

export function growthTools(data,{days,through,mine},catalog){
  const hide=mine==='hide';
  if(hide)check(typeof data?.mine?.current==='boolean');
  check(count(days) && days>0 && days%2===0 && data?.days===days &&
    date(through) && data.through===through && date(data.from) &&
    Date.parse(through)-Date.parse(data.from)===(days-1)*dayMs &&
    Array.isArray(data.rows) && data.rows.length<=days);
  const dates=[...data.rows].sort((a,b)=>a.day.localeCompare(b.day));
  const catalogById=new Map(catalog.filter(t=>t.access!=='install').map(t=>[t.id,t]));
  const series=new Map();
  let prior='';
  for(const {day,rule,actionComplete,tools,mine:dayMine} of dates){
    check(date(day) && day>=data.from && day<=through && prior<day && growthRules.includes(rule) &&
      typeof actionComplete==='boolean' && Array.isArray(tools));
    prior=day;
    for(const {tool,opens,held,distributed,kept,actionOpens,keptActions,mine:toolMine} of tools){
      check(typeof tool==='string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(tool) &&
        !['site','noticeguide','pwncheck-kanon'].includes(tool) &&
        [opens,held,kept,actionOpens].every(count) && held+kept===opens &&
        (keptActions===null || count(keptActions)));
      if(!series.has(tool))series.set(tool,new Map());
      const map=series.get(tool);
      check(!map.has(day));
      const row={opens,held,kept,rule,distributed:distributedCount(rule,held,distributed),
        actionOpens,keptActions:actionComplete?keptActions:null};
      map.set(day,hide?withoutMine(row,toolMine,false):row);
    }
    if(hide){
      withoutMine({kept:sum(tools,'kept'),keptActions:sum(tools,'keptActions')},dayMine);
      const counts=ownerCounts(tools);
      check(counts.opens===dayMine.opens && counts.actions===dayMine.actions);
    }
  }
  if(dates.length!==days)return {missing:days-dates.length};

  const periods=[dates.slice(0,days/2),dates.slice(days/2)].map(part=>({
    start:part[0].day,end:part.at(-1).day,measured:part.every(d=>d.actionComplete)
  }));
  function totals(daily){
    const [before,after]=periods.map(({measured},i)=>aggregate(daily.slice(i*days/2,(i+1)*days/2),measured));
    return {daily,before,after,change:after.kept-before.kept};
  }
  const individual=Array.from(series,([id,map])=>({
    id,title:catalogById.get(id)?.title??id,
    ...totals(dates.map(d=>map.get(d.day)??{opens:0,held:0,kept:0,rule:d.rule,
      distributed:d.rule==='distributed'?0:null,actionOpens:0,keptActions:null}))
  }));
  const rows=productRows(individual,catalogById,'id',members=>
    totals(dates.map((d,i)=>aggregate(members.map(row=>row.daily[i]),d.actionComplete,d.rule))));
  const all=totals(dates.map((d,i)=>aggregate(rows.map(r=>r.daily[i]),d.actionComplete,d.rule)));
  if(hide){
    // Only the report-wide day has coverage counts. Never attribute a gap
    // or an estimated IP match to a particular tool without evidence.
    all.daily.forEach((r,i)=>{
      const {day,mine,rule,actionComplete}=dates[i];
      Object.assign(r,{day,mine,rule,actionPartial:!actionComplete || r.actionOpens!==r.opens});
    });
    all.before.mine=ownerCounts(dates.slice(0,days/2));
    all.after.mine=ownerCounts(dates.slice(days/2));
  }
  const gain=rows.filter(r=>r.change>0),loss=rows.filter(r=>r.change<0);
  const fresh=rows.filter(r=>!r.before.kept && r.after.kept);
  const lost=rows.filter(r=>r.before.kept && !r.after.kept);
  const both=rows.filter(r=>r.before.kept && r.after.kept);
  return {rows,periods,hide,days:dates.map(d=>d.day),mixed:dates.some(d=>d.rule!==dates[0].rule),
    catalogById,all,gain,loss,fresh,lost,both};
}

const filters={
  distributed:r=>r.daily.some(d=>d.distributed>0),
  all:()=>true,gain:r=>r.change>0,loss:r=>r.change<0,fresh:r=>!r.before.kept && r.after.kept>0,
  lost:r=>r.before.kept>0 && !r.after.kept,both:r=>r.before.kept && r.after.kept,
  actions:r=>r.after.keptActions>0,repeat:r=>r.before.keptActions>0 && r.after.keptActions>0,
  hidden:r=>[r.before,r.after].some(p=>p.mine?.opens || p.mine?.actions)
};
const name=(a,b)=>a.title.localeCompare(b.title,'en-CA');
const opens=(a,b)=>b.after.kept-a.after.kept || name(a,b);
const sorts={gain:(a,b)=>b.change-a.change||opens(a,b),loss:(a,b)=>a.change-b.change||opens(a,b),
  opens,actions:(a,b)=>(b.after.keptActions??-1)-(a.after.keptActions??-1)||opens(a,b),name};
export function rankedGrowth(rows,query,filter,sort){
  const q=query.trim().toLocaleLowerCase('en-CA');
  return rows.filter(r=>filters[filter](r) && matchesName(r,q)).sort(sorts[sort]);
}
