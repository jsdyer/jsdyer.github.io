// Swedavia v2. Dates and times on the wire are UTC, including the day in the URL.
const airportCode='ARN';
const utcDay=ms=>new Date(ms).toISOString().slice(0,10);
const today=()=>({airport:airportCode,date:utcDay(Date.now())});
const airport=()=>({airport:airportCode});

function selectAirport(q) {
  requireInput(q.airport===airportCode);
  return airport();
}

function selectDay(q) {
  const input=selectAirport(q);
  const date=Date.parse(q.date+'T00:00:00Z');
  requireInput(Number.isFinite(date) && q.date===utcDay(date));
  const today=Date.parse(utcDay(Date.now()));
  requireInput(date>=today-86400000 && date<=today+5*86400000);
  return {...input,date:q.date};
}

function timestamp(value) {
  if (!optional(value)) return null;
  // The provider documents UTC even where an offset suffix was omitted.
  const t=/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(value) ? value+'Z' : value;
  if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d.*(Z|[+-]\d\d:\d\d)$/.test(t)) return null;
  return iso(Date.parse(t));
}

async function swedavia(path,secret) {
  return readJSON('https://api.swedavia.se/'+path,{
    headers:{'Ocp-Apim-Subscription-Key':secret}
  },4_500_000);
}

// Support both camel-case API JSON and the title-case names in the v2 guide.
function field(record,key) {
  return record?.[key] ?? record?.[key[0].toUpperCase()+key.slice(1)];
}

async function airports({airport},secret) {
  const data=await swedavia('airportinfo/v2/airports',secret);
  const list=Array.isArray(data)?data:field(data,'airports');
  valid(Array.isArray(list));
  const selected=list.find(row=>(field(row,'iata') || row.IATA)===airport);
  const name=optional(field(selected,'displayName')) || optional(field(selected,'name'));
  valid(name);
  return {results:[{code:airport,name}]};
}

async function departures({airport,date},secret) {
  const data=await swedavia('flightinfo/v2/'+airport+'/departures/'+date,secret);
  const flights=field(data,'flights');
  const from=field(data,'from');
  valid(Array.isArray(flights) && flights.length>0 &&
    (!field(from,'departureAirportIata') || field(from,'departureAirportIata')===airport) &&
    (field(data,'numberOfFlights')==null || field(data,'numberOfFlights')===flights.length));
  const results=[];
  for (const item of flights) {
    const times=field(item,'departureTime');
    const details=field(item,'locationAndStatus');
    const flight=optional(field(item,'flightId'));
    const departure=timestamp(field(times,'scheduledUtc'));
    if (!departure || !flight || departure.slice(0,10)!==date) continue;
    results.push({
      flight,departure,projected:timestamp(field(times,'estimatedUtc')),
      terminal:optional(field(details,'terminal')),gate:optional(field(details,'gate')),
      status:optional(field(details,'flightLegStatusEnglish')) || optional(field(details,'flightLegStatus')),
      destination:optional(field(item,'arrivalAirportEnglish')) || optional(field(item,'arrivalAirportSwedish'))
    });
  }
  valid(results.length);
  return {results,truncated:results.length!==flights.length};
}

async function wait({airport},secret) {
  const data=await swedavia('waittimepublic/v2/airports/'+airport,secret);
  const list=Array.isArray(data)?data:field(data,'waitTimes') ?? [data];
  valid(Array.isArray(list) && list.length && list.length<=100);
  const now=Date.now();
  const results=list.map(row=>{
    const name=optional(field(row,'queueName'));
    const asOf=timestamp(field(row,'currentTime'));
    const value=field(row,'currentProjectedWaitTime');
    const overflow=field(row,'overflow');
    valid(name && asOf && typeof overflow==='boolean');
    const age=now-Date.parse(asOf);
    const fresh=age>=-60000 && age<=15*60000;
    // Swedavia specifically excludes estimates from overflowing queues.
    const minutes=!overflow && fresh && Number.isInteger(value) && value>=0 ? value : null;
    return {name,minutes,asOf,overflow,terminal:optional(field(row,'terminal')),
      fastTrack:field(row,'isFastTrack')===true};
  });
  return {results};
}

const routes={
  '/airports': {
    key:'SWEDAVIA_AIRPORTINFO_KEY',day:32,minute:2,ttl:21600,params:['airport'],
    validate:selectAirport,test:airport,load:airports
  },
  '/departures': {
    key:'SWEDAVIA_FLIGHTINFO_KEY',day:280,minute:6,ttl:600,params:['airport','date'],
    validate:selectDay,test:today,load:departures
  },
  '/wait': {
    key:'SWEDAVIA_WAITTIME_KEY',day:280,minute:2,ttl:360,params:['airport'],
    validate:selectAirport,test:airport,load:wait
  },
  ...dbRoutes,
  ...swissRoutes,
  ...schipholRoutes
};
