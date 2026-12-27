// One recorder per eligible document. Only keys from the public registry
// can leave this closure. Never hold DOM events for an asynchronous flush.
export function recorder(features,send,eligible) {
  const seen=new Set();
  let used=false,queue=[];
  function flush() {
    const batch=queue;
    queue=[];
    if(!eligible())return;
    // Six maximal IDs plus six choices fit the collector's 1000-byte limit.
    for(let i=0;i<batch.length;i+=6){
      send({marks:batch.slice(i,i+6),...(!used?{used:true}:{})});
      used=true;
    }
  }
  return function track(id,choice) {
    if(!eligible()||typeof id!=='string'||!Object.hasOwn(features,id))return;
    const spec=features[id];
    if(spec.finishes&&!seen.has(spec.finishes))return;
    const mark={id};
    if(choice!==undefined){
      if(typeof choice!=='string'||!Object.hasOwn(spec.choices||{},choice))return;
      const key=id+'|'+choice;
      if(seen.has(key))return;
      seen.add(key);
      mark.choice=choice;
    }
    if(!seen.has(id)){
      seen.add(id);
      mark.first=true;
    }else if(mark.choice===undefined)return;
    if(!queue.length)queueMicrotask(flush);
    queue.push(mark);
  };
}

export function observe(parent,tool,features,rule,send,allowed) {
  const doc=parent.document;
  const controller=new AbortController();
  const eligible=()=>!controller.signal.aborted&&allowed()&&doc.visibilityState==='visible'&&!doc.prerendering;
  const track=recorder(features,send,eligible);
  function handle(event) {
    if(!event.isTrusted||!eligible()||event.isComposing)return;
    // The tool always works independently of the optional usage report.
    try {rule(tool,event,track,features);} catch { /* unmatched control */ }
  }
  const options={capture:true,passive:true,signal:controller.signal};
  for(const type of ['click','change','submit','input'])doc.addEventListener(type,handle,options);
  const timeout=setTimeout(stop,30*60*1000);
  function stop() {
    clearTimeout(timeout);
    controller.abort();
  }
  parent.addEventListener('pagehide',stop,{once:true,signal:controller.signal});
  return stop;
}
