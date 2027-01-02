// Legacy installs retain their explicit DB binding until cutover. The VPS
// path can never substitute OUTAGE for a general-purpose SQL connection.
const operationContexts=new WeakMap();
function operationsDb(env,paused=false){
  const refs=new WeakMap();
  function prepare(sql,args=[]){
    const statement={
      bind(...params){return prepare(sql,params);},
      async all(){return (await batch([statement]))[0];},
      async run(){return statement.all();},
      async first(column){
        const row=(await statement.all()).results[0];
        if(!row)return null;
        if(column===undefined)return row;
        if(!Object.hasOwn(row,column))throw Error('No such column');
        return row[column];
      }
    };
    refs.set(statement,[sql,args]);
    return statement;
  }
  async function batch(statements){
    if(!statements.length)return [];
    const items=statements.map(statement=>{
      const item=refs.get(statement);
      if(!item||item[1].some(a=>a!==null&&typeof a!=='string'&&typeof a!=='boolean'&&!Number.isFinite(a)))
        throw Error('Unsupported operations statement');
      return item;
    });
    // While the old database is fenced, the reporting database has its
    // own last known copies of these two reference tables. No new D1 writes.
    const references=items.every(([sql])=>/^(SELECT (?:fetched,prefixes FROM crawler_lists|digest,expires FROM owner_traffic_exclusions)|CREATE TABLE IF NOT EXISTS owner_traffic_exclusions)\b/i.test(sql.trim()));
    if(paused&&!references)throw Error('Operations switch in progress');
    const reply=await vpsCall(env,{op:paused?'batch':'operations',items},references?1200:0);
    if(reply?.results?.length!==items.length||reply.results.some(r=>!Array.isArray(r.results)))
      throw Error('Incomplete operations batch');
    return reply.results;
  }
  return {prepare,batch};
}
function storageContext(env){
  if(!env.STORAGE_MODE||env.STORAGE_MODE==='d1')return env;
  if(!['vps','paused'].includes(env.STORAGE_MODE)||!env.REPORTING_VPS||!env.OUTAGE)
    throw Error('Incomplete operations configuration');
  if(!operationContexts.has(env)){
    const context=Object.create(env);
    Object.defineProperty(context,'DB',{value:operationsDb(env,env.STORAGE_MODE==='paused')});
    operationContexts.set(env,context);
  }
  return operationContexts.get(env);
}
function outageDb(env){
  if(env.OUTAGE)return env.OUTAGE;
  if(!env.STORAGE_MODE||env.STORAGE_MODE==='d1')return env.DB;
  throw Error('Missing isolated outage store');
}
