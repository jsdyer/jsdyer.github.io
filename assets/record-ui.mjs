export const $=id=>document.getElementById(id);
export function node(tag,text,cls){
  const n=document.createElement(tag);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
export function link(text,path){const a=node('a',text);a.href=path;return a;}
export const fold=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
export async function read(path){
  const r=await fetch(path,{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-cache',signal:AbortSignal.timeout(15000)});
  if(!r.ok)throw Error('Missing edition');
  return r.json();
}
