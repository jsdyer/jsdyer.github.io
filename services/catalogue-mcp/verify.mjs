// Real MCP client exercising the local process from outside its working directory.
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {Client} from '@modelcontextprotocol/client';
import {StdioClientTransport} from '@modelcontextprotocol/client/stdio';

const args=process.argv.slice(2);
assert.ok(!args.length || (args.length===1 && args[0]==='--built'));
const server=fileURLToPath(new URL('server.mjs',import.meta.url));
const client=new Client({name:'coolcode-check',version:'1.0.0'});
// The SDK normally strips network settings from the child's environment.
// Preserve an explicit Node proxy opt-in for the live check, never the full environment.
const network = process.env.NODE_USE_ENV_PROXY === '1' && !args.length
  ? Object.fromEntries(['NODE_USE_ENV_PROXY','NODE_EXTRA_CA_CERTS','HTTPS_PROXY','https_proxy','NO_PROXY','no_proxy']
      .filter(key=>process.env[key]).map(key=>[key,process.env[key]]))
  : {};
const transport=new StdioClientTransport({command:process.execPath,args:[server,...args],
  env:network,
  cwd:fileURLToPath(new URL('../',import.meta.url))});
async function call(name,params={}) {
  const reply=await client.callTool({name,arguments:params});
  if (reply.isError) throw Error(reply.content[0].text);
  assert.deepEqual(JSON.parse(reply.content[0].text),reply.structuredContent);
  return reply.structuredContent;
}
try {
  await client.connect(transport);
  const {tools}=await client.listTools();
  assert.deepEqual(tools.map(t=>t.name).sort(),['get_tool','list_categories','search_tools']);
  assert.ok(tools.every(t=>t.annotations.readOnlyHint));
  const {count,categories}=await call('list_categories');
  assert.equal(count,categories.reduce((s,c)=>s+c.count,0));
  const result=await call('search_tools',{query:'ATIP',access:'browser',limit:3});
  assert.equal(result.tools[0].id,'atip');
  const entry=await call('get_tool',{id:'atip'});
  assert.equal(entry.url,'https://coolcode.ca/atip/');
  assert.ok((await client.callTool({name:'get_tool',arguments:{id:'missing-tool-invalid-id'}})).isError);
  console.log('Verified '+count+' tools in '+categories.length+' categories. '+result.total+
    ' ATIP matches. '+entry.title+' · '+entry.url+' ('+(args.length?'local build':'public API')+')');
} finally {
  await client.close();
}
