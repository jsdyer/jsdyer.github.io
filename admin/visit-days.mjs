// A second tool can open after UTC midnight. Keep its own date and the
// original source. Neither a per-day conversion rate nor a count of distinct
// browsers across days can be reconstructed from these totals.
const sources=['google','duckduckgo','bing','googleOther','other'];
const count=n=>Number.isSafeInteger(n) && n>=0;
const date=s=>typeof s==='string' && /^\d{4}-\d\d-\d\d$/.test(s) &&
  Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
const check=ok=>{if(!ok)throw Error('Invalid visit totals');};

export function visitDays(data){
  check(date(data?.today) && Array.isArray(data.days) && data.days.length<=30);
  const seen=new Set();
  const totals=sources.map(key=>({key,starts:0,seconds:0}));
  const days=data.days.map(row=>{
    check(date(row?.day) && row.day<=data.today && !seen.has(row.day) && typeof row.limited==='boolean');
    seen.add(row.day);
    const {day,first,returning,starts,seconds,limited}=row;
    check([first,returning,starts,seconds].every(count));
    let n=0,m=0;
    for(const total of totals){
      const source=row.sources?.[total.key];
      check(count(source?.starts) && count(source.seconds));
      total.starts+=source.starts;
      total.seconds+=source.seconds;
      n+=source.starts;
      m+=source.seconds;
    }
    check(n===starts && m===seconds);
    return {day,first,returning,starts,seconds,limited,current:day===data.today};
  }).sort((a,b)=>b.day.localeCompare(a.day));
  return {days,totals};
}
