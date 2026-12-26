import {sources,filePath,search} from './engine.mjs'
import {settings, keys} from './config.mjs'

const cache=new Map()
let active=0
async function read(key,file){
  const path=filePath(key,file)
  if(!cache.has(path)){
    // Fixed same-site paths only. No visitor query or file URL in a request.
    const pending=fetch(path,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(settings.timeout)})
      .then(r=>{if(!r.ok)throw Error('Unavailable');return r.json()})
      .catch(e=>{cache.delete(path);throw e})
    cache.set(path,pending)
  }
  return cache.get(path)
}
self.onmessage=async({data:{id,selection}})=>{
  active=id
  const queue=selection.collection?[selection.collection]:[...keys]
  async function consume(){
    while(active===id && queue.length){
      const key=queue.shift(),src=sources[key]
      try{
        const data=await Promise.all(src.files.map(file=>read(key,file)))
        if(active!==id)return
        const batch=search(key,data,selection)
        self.postMessage({id,key,batch})
      }catch{
        if(active===id)self.postMessage({id,key,error:true})
      }
    }
  }
  await Promise.all(Array.from({length:settings.parallel},()=>consume()))
}
