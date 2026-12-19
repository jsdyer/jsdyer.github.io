// DB InfraGO AG, FaSta v2. Station numbers correspond to the twelve DB station plans
// linked from Transit Receipt. They are not EVA passenger timetable identifiers.
const dbStations = new Set(['1071','855','1343','1401','1866','2514','2545','3320','3631','4234','4593','6071']);

function dbRequest({station}) {
  requireInput(dbStations.has(station));
  return {station:Number(station)};
}

async function dbFacilities({station}, [id,secret]) {
  const data = await readJSON('https://apis.deutschebahn.com/db-api-marketplace/apis/fasta/v2/stations/'+station,{
    headers:{'DB-Client-ID':id,'DB-Api-Key':secret}
  }, 400_000);
  const name=optional(data?.name);
  const items=data?.facilities;
  valid(name && data.stationnumber===station && Array.isArray(items) && items.length>0 && items.length<=400);
  const seen=new Set();
  const results=items.map(item=>{
    const number=item?.equipmentnumber;
    valid(Number.isSafeInteger(number) && number>0 && !seen.has(number) &&
      item.stationnumber===station && ['ELEVATOR','ESCALATOR'].includes(item.type) &&
      ['ACTIVE','INACTIVE','UNKNOWN'].includes(item.state));
    seen.add(number);
    const date=optional(item.operationalResumeDate);
    const plannedReturn=item.state==='INACTIVE' && date && /^\d{4}-\d\d-\d\d$/.test(date) &&
      Number.isFinite(Date.parse(date)) && new Date(date).toISOString().slice(0,10)===date ? date : null;
    return {id:number,type:item.type,state:item.state,description:optional(item.description),
      reason:optional(item.stateExplanation),plannedReturn};
  });
  return {station,name,results};
}

const dbRoutes={
  '/facilities':{
    key:'DB_CLIENT_ID',second:'DB_CLIENT_SECRET',day:6800,minute:20,ttl:180,
    params:['station'],validate:dbRequest,test:()=>dbRequest({station:'1071'}),load:dbFacilities
  }
};
