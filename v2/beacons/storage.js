import {getDesign,setDesign} from './editor.js?v=architecture';
import {validId,validKey,loadLight,createLight,updateLight,removeLight} from './api.js';

const $ = id => document.getElementById(id);
const panel = $('storage');
panel.innerHTML = `
  <div class="keep-grid">
    <div>
      <h2>Keep your lighthouse</h2>
      <p>Save a named light in the CoolCode preview without an account. Anyone with its link can see the design, name and optional keeper. Use a nickname. Saved lights stay out of public listings. This is a trial. You can also download a copy of your settings below.</p>
      <div class="keep-actions"><button id="save-light" class="keep-primary">Save my lighthouse</button>
        <button id="duplicate-light" hidden>Save as a new light</button></div>
      <p id="keep-status" role="status" aria-live="polite"></p>
      <div id="own-light" hidden>
        <h3 id="saved-title"></h3>
        <label for="public-link">Share this viewing link</label>
        <input id="public-link" readonly>
        <div class="keep-actions"><button data-copy="public-link">Copy link</button><a id="open-light" target="_blank" rel="noopener noreferrer">View saved light ↗</a></div>
        <details><summary>Put this light in a web garden</summary>
          <p>This 250 × 250 window follows your saved changes. Keep it on a test page while V2 is unlisted.</p>
          <label for="embed-light">HTML for your site</label>
          <textarea id="embed-light" readonly rows="5"></textarea><button data-copy="embed-light">Copy HTML</button>
        </details>
        <details id="backup-light"><summary>Back up your private edit code</summary>
          <p>Anyone with this code can change or delete this light. Keep it somewhere private. If you lose both the code and this browser’s copy, there is no account reset.</p>
          <button id="show-code" aria-expanded="false">Show edit code</button>
          <div id="code-box" hidden><label for="private-code">Private edit code</label><textarea id="private-code" readonly rows="4" autocomplete="off" spellcheck="false"></textarea><button data-copy="private-code">Copy private code</button></div>
        </details>
        <details><summary>Remove this lighthouse</summary><p>Deleting it stops the viewing link and embedded light from working. The design stays in the editor until you leave.</p><button id="remove-light">Delete saved lighthouse</button></details>
      </div>
    </div>
    <div>
      <h2>My lights</h2>
      <p id="shelf-note">This browser remembers the edit codes for lights you save or reopen here. Back up each code before clearing site data or changing devices.</p>
      <ul id="saved-lights"></ul>
      <details id="restore-box"><summary>Open with a private edit code</summary>
        <label for="restore-code">Paste the complete code from your backup</label>
        <input type="password" id="restore-code" autocomplete="off" spellcheck="false">
        <button id="restore-light">Open for editing</button>
      </details>
      <details><summary>Save or open a design file</summary>
        <p>A design file keeps the artwork settings, names and rhythm on your computer. It contains no edit code. Opening it starts a separate copy.</p>
        <button id="export-design">Download design</button>
        <label for="import-design">Open a saved design (.json)</label>
        <input type="file" id="import-design" accept=".json,application/json">
      </details>
      <details><summary>How saving works</summary><p>Names can repeat. Each light has its own address. Changes appear there the next time someone loads it after you save. Saving a new copy gives it a separate address and code.</p>
        <p>CoolCode stores the design and a one-way check for the code. Temporary network limits help control spam. On a shared computer, back up your code and forget this browser’s copy when you finish.</p>

      </details>
    </div>
  </div>`;
const prefix = 'coolcode:beacon:';
const lights = new Map();
let owner = null, busy = false, dirty = false;
const status = message => { $('keep-status').textContent = message; };
const warn = () => { $('shelf-note').textContent = 'Browser storage is unavailable. Back up each private edit code before you leave this tab.'; };
try {
  for (let i=0;i<localStorage.length;i++) {
    const k = localStorage.key(i);
    if (!k?.startsWith(prefix)) continue;
    const id = k.slice(prefix.length);
    let item;
    try { item = JSON.parse(localStorage.getItem(k)); } catch { continue; }
    if (validId(id) && validKey(item?.key) && typeof item.name === 'string') lights.set(id,item);
  }
} catch { warn(); }
function shelf() {
  const list = $('saved-lights');
  list.replaceChildren();
  if (!lights.size) {
    const empty = document.createElement('li');
    empty.textContent = 'No saved lights in this browser yet.';
    list.append(empty);
  }
  for (const [id,item] of lights) {
    const li = document.createElement('li'), button = document.createElement('button');
    button.textContent = item.name + ' · ' + id.slice(0,6);
    button.addEventListener('click',()=>open(id,item.key));
    const drop = document.createElement('button');
    drop.textContent = 'Forget';
    drop.setAttribute('aria-label','Forget the code for '+item.name+' on this device');
    drop.onclick = ()=>{
      if (busy || !confirm('Forget this code on this device? The saved light stays online. You will need a backup to edit it again.')) return;
      try {localStorage.removeItem(prefix+id);}
      catch {status('Could not remove the stored code. Clear site data on this device.');return;}
      lights.delete(id);
      if (owner?.id === id) {
        const changed = dirty;
        select(null);
        dirty = changed;
      } else shelf();
      status('Forgot the local code. The online light is unchanged.');
    };
    li.append(button,drop); list.append(li);
  }
}
function hideCode() {
  $('private-code').value = '';
  $('code-box').hidden = true;
  $('show-code').textContent = 'Show edit code';
  $('show-code').setAttribute('aria-expanded','false');
}
function select(id,key,name) {
  hideCode();
  owner = id ? {id,key} : null;
  dirty = false;
  for (const el of panel.querySelectorAll('details')) el.open = false;
  for (const field of ['own-light','duplicate-light']) $(field).hidden = !owner;
  $('save-light').textContent = owner ? 'Update this lighthouse' : 'Save my lighthouse';
  if (owner) {
    const item = {name,key};
    lights.set(id,item);
    try {localStorage.setItem(prefix+id,JSON.stringify(item));} catch {warn();}
    const url = 'https://coolcode.ca/v2/beacons/light/?id='+id;
    $('saved-title').textContent = name + ' · ' + id.slice(0,6);
    $('public-link').value = $('open-light').href = url;
    $('embed-light').value = '<iframe src="'+url+'" width="250" height="250" title="CoolCode Coast lighthouse" loading="lazy" referrerpolicy="no-referrer" style="border:0"></iframe>\n<a href="'+url+'">Visit my lighthouse</a>';
  }
  shelf();
}
function forget() {
  const id = owner.id;
  lights.delete(id);
  select(null);
  try {localStorage.removeItem(prefix+id); return true;} catch {return false;}
}
async function run(message,fn) {
  if (busy) return;
  busy = true;
  const editor = $('editor');
  editor.inert = true;
  panel.setAttribute('aria-busy','true');
  status(message);
  try {await fn();}
  catch (e) {status(e.message);$('keep-status').scrollIntoView({block:'nearest'});}
  finally {busy=false; editor.inert=false; panel.removeAttribute('aria-busy');}
}
function open(id,key) {
  if (dirty && !confirm('Replace the unsaved design in the editor?')) return;
  run('Opening light…',async()=>{
    const design = await loadLight(id,key);
    setDesign(design);
    select(id,key,design.name);
    $('restore-code').value = '';
    status('Opened for editing. Save updates to keep the same viewing link.');
    $('editor').scrollIntoView({block:'start'});
  });
}
function save(fresh) {
  const design = getDesign();
  if (!design) {status('Check the name and timing fields in the designer before saving.');return;}
  run('Saving light…',async()=>{
    if (!owner || fresh) {
      const {id,key} = await createLight(design);
      if (!validId(id)||!validKey(key)) throw Error('The service did not return a complete edit code.');
      select(id,key,design.name);
      $('backup-light').open = true;
      status('Saved. Back up your private edit code below. Only share the viewing link.');
    } else {
      await updateLight(owner.id,owner.key,design);
      select(owner.id,owner.key,design.name);
      status('Updated. The same link now shows your changes.');
    }
  });
}
$('save-light').onclick = ()=>save(false);
$('duplicate-light').onclick = ()=>save(true);
$('show-code').onclick = ()=>{
  if (!$('code-box').hidden) return hideCode();
  $('private-code').value = owner.id+'.'+owner.key;
  $('code-box').hidden = false;
  $('show-code').textContent = 'Hide edit code';
  $('show-code').setAttribute('aria-expanded','true');
};
$('backup-light').ontoggle = ()=>{if (!$('backup-light').open) hideCode();};
$('restore-light').onclick = ()=>{
  const parts = $('restore-code').value.trim().split('.');
  if (parts.length!==2 || !validId(parts[0]) || !validKey(parts[1])) return status('Paste the whole private edit code, including the dot.');
  open(...parts);
};
$('remove-light').onclick = ()=>{
  if (!owner || !confirm('Permanently delete this saved lighthouse and disable its viewing link?')) return;
  run('Removing…',async()=>{
    await removeLight(owner.id,owner.key);
    forget();
    dirty = true;
    status('Deleted. The design is still here if you want to save a new copy.');
  });
};
for (const button of panel.querySelectorAll('[data-copy]')) button.onclick = async()=>{
  const input = $(button.dataset.copy);
  try {await navigator.clipboard.writeText(input.value);status(button.textContent.includes('private')?'Private code copied. Keep it safe.':'Copied.');}
  catch {input.focus();input.select();status('Text selected. Use your device’s Copy command.');}
};
$('export-design').onclick = ()=>{
  const design = getDesign();
  if (!design) return status('Complete the design before downloading it.');
  const url = URL.createObjectURL(new Blob([JSON.stringify(design,null,2)],{type:'application/json'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'coolcode-lighthouse.json';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
};
$('import-design').onchange = ()=>{
  const file = $('import-design').files[0];
  $('import-design').value = '';
  if (!file || (dirty && !confirm('Replace the unsaved design in the editor?'))) return;
  run('Opening file…',async()=>{
    try {
      if (file.size > 4096) throw Error();
      setDesign(JSON.parse(await file.text()));
    } catch { throw Error('Choose a valid CoolCode lighthouse design file.'); }
    select(null);
    dirty = true;
    status('Opened a separate copy. Save it to get a new viewing link.');
    $('editor').scrollIntoView({block:'start'});
  });
};
document.addEventListener('designchange',()=>{
  dirty = true;
  status(owner?'Unsaved changes. The link still shows your last save.':'This design has not been saved.');
});
window.addEventListener('beforeunload',event=>{
  if (dirty || busy) {event.preventDefault();event.returnValue = true;}
});
window.addEventListener('pagehide',()=>{hideCode();$('restore-code').value='';});
shelf();
const copy = new URL(location.href).searchParams.get('copy');
if (copy) run('Opening a copy…',async()=>{
  const design = await loadLight(copy);
  setDesign({...design,keeper:''});
  status('You are making a separate copy. Pick your own name and keeper before saving.');
});
