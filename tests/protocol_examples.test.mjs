import test from 'node:test';
import assert from 'node:assert/strict';
import {examples} from '../protocol-cabinet/examples.mjs';
import {httpCapture,dnsCapture,mailCapture} from '../protocol-cabinet/capture.mjs';

test('every teaching capture passes the normal reader and has a note for each entry',()=>{
  for(const [key,sample] of Object.entries(examples)){
    const mode=key.split('/')[0];
    const rows=mode==='http'?httpCapture(JSON.parse(sample.raw)):mode==='dns'?dnsCapture(JSON.parse(sample.raw)):mailCapture(sample.raw);
    assert.equal(rows.length,sample.notes.length,key);
    assert.ok(sample.notes.every(note=>note.length>0));
  }
});
test('the slowest HTTP entry is distinct from the missing image',()=>{
  const rows=httpCapture(JSON.parse(examples['http/slow'].raw));
  assert.equal(Math.max(...rows.map(r=>r.ms)),900);
  assert.equal(rows.find(r=>r.group==='404').ms,14);
});
test('three empty replies retain their distinct DNS outcomes',()=>{
  assert.deepEqual(dnsCapture(JSON.parse(examples['dns/nxdomain'].raw)).map(r=>r.group),['NOERROR','NXDOMAIN','SERVFAIL']);
});
test('delivery intervals normalize offsets and leave missing time zones unknown',()=>{
  const rows=mailCapture(examples['smtp/zones'].raw);
  assert.equal(rows[1].utc,'2025-03-04 12:00:12 UTC');
  assert.equal(rows[1].interval,'12 s since the previous stamp');
  assert.equal(mailCapture(examples['smtp/zones'].raw.replace('-0400','-0000'))[1].interval,'');
  assert.equal(mailCapture(examples['smtp/delay'].raw)[2].interval,'4 min 56 s since the previous stamp');
});

test('the printable guide links to every interactive example', async () => {
  const {readFile} = await import('node:fs/promises');
  const html = await readFile(new URL('../protocol-cabinet/examples/index.html', import.meta.url), 'utf8');
  const links = [...html.matchAll(/href="\.\.\/#([^"]+)"/g)].map(match=>match[1]);
  assert.deepEqual(links.sort(),Object.keys(examples).sort());
});
