// By Jeffrey Dyer. The SDK owns stdout. No log of queries, results or sessions.
import {McpServer} from '@modelcontextprotocol/server';
import {serveStdio} from '@modelcontextprotocol/server/stdio';
import * as z from 'zod/v4';
import {access,loader,search,slug,validate} from './catalogue.mjs';

const built=process.argv.length===3 && process.argv[2]==='--built';
if (process.argv.length!==2 && !built) throw Error('Usage: node server.mjs [--built]');
const read = built ? async () => {
  const {readFile}=await import('node:fs/promises');
  return validate(JSON.parse(await readFile(new URL('../../dist/api/v1/tools.json',import.meta.url),'utf8')));
} : loader();

const problem = text => ({isError:true,content:[{type:'text',text}]});
serveStdio(()=>{
  const server = new McpServer({name:'coolcode',version:'1.0.0'});
  function tool(name,description,inputSchema,run) {
    server.registerTool(name,{
      description, inputSchema,
      annotations:{readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:!built}
    }, async args=>{
      try {
        const result=run(await read(),args);
        if (!result) return problem('No such public tool ID. Use search_tools to find a current ID.');
        return {content:[{type:'text',text:JSON.stringify(result)}],structuredContent:result};
      } catch {
        return problem('The CoolCode catalogue is unavailable or invalid. Try again later.');
      }
    });
  }
  tool('list_categories','List public CoolCode categories with IDs, names and tool counts.',
    z.strictObject({}), data=>({count:data.count,categories:data.categories}));
  tool('search_tools','Find CoolCode tools by keywords in ID, title, description or tags. All words must match. Use short terms like ATIP or grocery prices. Returns directory entries only.',
    z.strictObject({
      query:z.string().trim().min(1).max(160).regex(/[\p{L}\p{N}]/u),
      category:slug.optional().describe('Exact category ID from list_categories'),
      access:access.optional(), limit:z.int().min(1).max(20).default(8),
      offset:z.int().min(0).max(10000).default(0)
    }),search);
  tool('get_tool','Get a public CoolCode catalogue entry by exact tool ID, including its keywords, destination and source code link. The tool itself is never run.',
    z.strictObject({id:slug}), (data,{id})=>data.tools.find(t=>t.id===id));
  return server;
});
