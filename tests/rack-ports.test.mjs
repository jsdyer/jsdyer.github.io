import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const suggest = runInNewContext(readFileSync(new URL('../rack-recipes/recipe.js',import.meta.url),'utf8')+'\nportSuggestions');
test('reserved ports include later services, multiple collisions and wraparound',()=>{
 const choices=[65535,65535,65535,1024,1026,0,0,1.5,1.5].map((port,id)=>({id,port}));
 const result=suggest(choices);
 assert.equal(result.size,2);
 assert.equal(result.get(1).other,0);
 assert.equal(result.get(1).candidate,1025);
 assert.equal(result.get(2).candidate,1027);
 assert.equal(choices[1].port,65535);
});
