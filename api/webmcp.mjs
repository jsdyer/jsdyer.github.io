// Read-only calls over the already downloaded catalogue. No network or storage.
import {search} from './search.mjs';

const slug={type:'string',pattern:'^[a-z0-9]+(?:-[a-z0-9]+)*$',maxLength:100};
const schema=(properties,required=[])=>({type:'object',properties,required,additionalProperties:false});
const descriptors=[
  {
    name:'search_tools',
    description:'Find public CoolCode tools by words in the title, ID, description or tags. All words must match. Use short keywords like ATIP. Use get_tool for a single match.',
    inputSchema:schema({
      query:{type:'string',minLength:1,maxLength:160},
      category:{...slug,description:'Category ID returned by list_categories'},
      access:{type:'string',enum:['browser','install']},
      limit:{type:'integer',minimum:1,maximum:20,default:8},
      offset:{type:'integer',minimum:0,maximum:10000,default:0}
    },['query'])
  },
  {
    name:'get_tool',description:'Look up a public catalogue record by exact ID. Returns its description, destination, keywords and source code link without opening it.',
    inputSchema:schema({id:slug},['id'])
  },
  {
    name:'list_categories',description:'List public CoolCode categories with IDs, titles and counts for use in search_tools.',
    inputSchema:schema({})
  }
];
const validSlug=s=>typeof s==='string' && s.length<=100 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);

function lookup(index,tool,args) {
  if(!args || typeof args!=='object' || Array.isArray(args) ||
     Object.keys(args).some(key=>!Object.hasOwn(tool.inputSchema.properties,key)))
    throw Error('Use only the inputs listed for this action.');
  if(tool.name==='list_categories')return {count:index.count,categories:index.categories};
  if(tool.name==='get_tool'){
    if(!validSlug(args.id))throw Error('Enter a public tool ID, such as planehere.');
    const item=index.tools.find(t=>t.id===args.id);
    if(!item)throw Error('No tool with that ID. Try Search tools to find the current ID.');
    return item;
  }
  const {query,category,access,limit=8,offset=0}=args;
  if(typeof query!=='string' || query.length>160 || !/[\p{L}\p{N}]/u.test(query))
    throw Error('Use keywords with a letter or number, up to 160 characters.');
  if((category!==undefined && !validSlug(category)) ||
     (access!==undefined && !['browser','install'].includes(access)) ||
     !Number.isInteger(limit) || limit<1 || limit>20 || !Number.isInteger(offset) || offset<0 || offset>10000)
    throw Error('Check the category, access type, limit and offset.');
  return search(index,{query:query.trim(),category,access,limit,offset});
}

const $=id=>document.getElementById('wm-'+id);
function node(tag,text) {
  const el=document.createElement(tag);
  el.textContent=text;
  return el;
}
function button(label,fn) {
  const el=node('button',label);
  el.type='button';
  el.addEventListener('click',fn);
  return el;
}

function render(name,args,result,source,run) {
  $('name').textContent=name;
  const output=$('output');
  output.replaceChildren();
  const list=node('ul','');
  let status;
  if(name==='search_tools'){
    const {total,tools,offset,nextOffset}=result;
    status=total+(total===1?' match':' matches');
    output.append(node('p',tools.length?'Showing '+(offset+1)+'–'+(offset+tools.length)+' for “'+args.query+'”. Select a tool for details.':
      total?'No more results at this offset.':'No matches for “'+args.query+'”. Try fewer words.'));
    for(const t of tools) {
      const row=node('li','');
      row.append(button(t.title,()=>run('get_tool',{id:t.id})),node('code',t.id));
      list.append(row);
    }
    output.append(list);
    if(offset)output.append(button('← Previous results',()=>run(name,{...args,offset:Math.max(0,offset-(args.limit??8))})));
    if(nextOffset!==null)output.append(button('Next results →',()=>run(name,{...args,offset:nextOffset})));
  }else if(name==='get_tool'){
    status=result.id;
    output.append(node('h3',result.title),node('p',result.description));
    const destination=node('a',result.access==='browser'?'Open tool ↗':'Installation guide ↗');
    const sourceLink=node('a','Source code ↗');
    destination.href=result.url;
    sourceLink.href=result.source;
    output.append(destination,sourceLink);
  }else{
    status=result.count+' tools · '+result.categories.length+' categories';
    for(const c of result.categories){
      const row=node('li','');
      row.append(node('span',c.title+' · '+c.count),node('code',c.id));
      list.append(row);
    }
    output.append(list);
  }
  $('status').textContent=source+' · '+status;
  $('json').textContent=JSON.stringify({request:{name,arguments:args},response:result},null,2);
  $('trace').hidden=false;
}

export async function enable(index) {
  const form=$('form'), action=$('action'), submit=$('run');
  let context;
  const controller=new AbortController();
  function execute(tool,args,source) {
    const result=lookup(index,tool,args);
    render(tool.name,args,result,source,run);
    return result;
  }
  function preview(text) {
    context=null;
    $('mode').removeAttribute('data-native');
    $('mode').textContent='Local preview';
    $('help').textContent=text+' Preview calls use the same catalogue and search in this tab.';
  }
  async function run(name,args) {
    const tool=descriptors.find(t=>t.name===name);
    submit.disabled=true;
    try{
      // Validate before handing the request to the browser. Input errors
      // must stay distinct from a missing or disabled experimental API.
      const localResult=lookup(index,tool,args);
      if(context) {
        try{
          const native=(await context.getTools()).find(t=>t.name===name);
          if(!native)throw Error();
          await context.executeTool(native,args);
          return;
        }catch{
          preview('The browser could not run WebMCP here.');
        }
      }
      render(name,args,localResult,'Local preview',run);
    }catch(err){
      $('name').textContent=name;
      $('status').textContent='Check input';
      $('output').replaceChildren(node('p',err.message));
      $('trace').hidden=true;
      $('json').textContent='';
    }finally{submit.disabled=false}
  }
  function select() {
    const search=action.value==='search_tools', detail=action.value==='get_tool';
    $('terms').hidden=$('query').disabled=!search;
    $('lookup').hidden=$('id').disabled=!detail;
    submit.textContent=search?'Run search':detail?'Look up tool':'List categories';
  }
  action.addEventListener('change',select);
  form.addEventListener('submit',event=>{
    event.preventDefault();
    const args=action.value==='search_tools'?{query:$('query').value.trim(),limit:3}:
      action.value==='get_tool'?{id:$('id').value.trim()}:{};
    run(action.value,args);
  });
  select();
  preview('This browser has no active WebMCP interface.');
  $('controls').hidden=false;
  try{
    const api=document.modelContext;
    if(typeof api?.registerTool!=='function')return;
    for(const tool of descriptors){
      await api.registerTool({...tool,annotations:{readOnlyHint:true},
        execute:async(args={})=>execute(tool,args,'WebMCP')},{signal:controller.signal});
    }
    if(typeof api.getTools!=='function'||typeof api.executeTool!=='function'){
      preview('Tools are registered, but this browser cannot run them from the page.');
      return;
    }
    context=api;
    $('mode').dataset.native='';
    $('mode').textContent='WebMCP ready · 3 tools';
    $('help').textContent='These buttons call WebMCP in this tab. Calls from a browser assistant appear here too.';
  }catch{
    controller.abort();
    preview('This browser could not register the WebMCP tools.');
  }
}
