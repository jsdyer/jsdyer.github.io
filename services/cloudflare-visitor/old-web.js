// These events never enter countEvent, reach, referral or pageview tables.
// Keep the city vocabulary lazy on the gateway's other request paths.
let oldWebCities;
function oldWebPlace(city) {
  if(typeof city!=='string'||!/^city[a-z0-9]{3,70}$/.test(city))return false;
  if(!oldWebCities)oldWebCities=new Set(("OLD_WEB_CITIES").split(' '));
  return oldWebCities.has(city);
}
const oldWebKeys=new Set(['type','tool','experience','open','year','city','automated']);
async function recordOldWeb(db,request,input,now){
  const {experience,open,year,city}=input;
  const invalid=()=>errorResponse(400,'Unknown Old Web choice.');
  if(input.tool!=='site'||!['explorer','canada','evening'].includes(experience)||
     Object.keys(input).some(key=>!oldWebKeys.has(key)))return invalid();
  if(automationDetection(request,input.automated).family!==null)return {status:204};
  const rows=[];
  if(open!==undefined){
    if(open!==true)return invalid();
    rows.push(['open','']);
  }
  if(year!==undefined){
    if(!Number.isInteger(year)||year<(experience==='evening'?1984:1948)||year>2026)return invalid();
    rows.push(['year',String(year)]);
  }
  if(city!==undefined){
    if(experience==='explorer'||!oldWebPlace(city))return invalid();
    rows.push(['city',city]);
  }
  if(!rows.length)return invalid();
  // Separate quota, so exploring many years cannot crowd out pageview events.
  if(!await allowed(db,request,now,'old-web'))return errorResponse(429,'Please try again later.');
  const values=rows.map(()=>'(?,?,?,?,1)').join(',');
  await db.prepare('INSERT INTO old_web_daily(day,experience,dimension,value,total) VALUES '+values+
    ' ON CONFLICT(day,experience,dimension,value) DO UPDATE SET total=total+1')
    .bind(...rows.flatMap(([dimension,value])=>[dayOf(now),experience,dimension,value])).run();
  return {status:204};
}

async function oldWebReport(db,url,now){
  const options=url.searchParams.getAll('days');
  if(options.length>1 || (options.length && !['7','30','90','365'].includes(options[0])))
    return errorResponse(400,'Choose 7, 30, 90 or 365 UTC days.');
  const days=Number(options[0]||7),through=dayOf(now),from=dayOf(new Date(now.getTime()-(days-1)*dayMs));
  const {results}=await db.prepare(
    'SELECT experience,dimension,value,SUM(total) AS n FROM old_web_daily WHERE day BETWEEN ? AND ? '+
    'GROUP BY experience,dimension,value ORDER BY n DESC,experience,value')
    .bind(from,through).all();
  const experiences=['explorer','canada','evening'].map(id=>({id,opens:0}));
  const years=[],cities=[];
  for(const {experience,dimension,value,n} of results){
    if(dimension==='open')experiences.find(item=>item.id===experience).opens=n;
    if(dimension==='year')years.push({experience,year:Number(value),count:n});
    if(dimension==='city')cities.push({experience,city:value,count:n});
  }
  return {body:{days,from,through,availableFrom:'2026-12-26',experiences,years,cities}};
}
