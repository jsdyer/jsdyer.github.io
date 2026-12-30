// Address rules affect every browser sharing that public address. Keep this
// separate from the local browser switch and load only on explicit expansion.
export function initializeAddressExclusions(root,session,request){
  if(!root)return;
  const el=(tag,text='')=>{const n=document.createElement(tag);n.textContent=text;return n;};
  const button=text=>{const b=el('button',text);b.type='button';return b;};
  const panel=el('details'), title=el('summary','Optional · Mark an exact IP address');
  const note=el('p','Use this for a connection you control. Everyone sharing that public IP will count as yours in the Growth filter. An address can change or be reassigned. Marking the browser is more precise on shared networks.');
  const history=el('p','Earlier visits can be estimated for the last seven UTC dates. After adding a rule, reopen signed-in Admin from each matching IP before the rule or data expires. The first matching Admin request starts the estimate automatically.');
  const form=el('form');
  form.autocomplete='off';
  const target=el('select'), period=el('select'), input=el('input');
  const label=(text,control)=>{const node=el('label',text+' ');node.append(control);return node;};
  target.add(new Option('This connection','current'));
  target.add(new Option('Enter an address','add'));
  for(const [name,n] of [['24 hours',1],['7 days',7],['30 days',30],['Until removed',0]])period.add(new Option(name,String(n)));
  input.type='text';
  input.autocomplete='off';
  input.autocapitalize='none';
  input.spellcheck=false;
  input.maxLength=48;
  input.placeholder='One address, no ranges';
  const manual=label('IPv4 or IPv6',input);
  const submit=el('button','Mark IP as mine');
  submit.type='submit';
  const refresh=button('Refresh IP rules');
  const status=el('p'),list=el('ul');
  status.setAttribute('role','status');
  const help=el('p','Only the exact address matches. A device may alternate between IPv4 and IPv6. We store a keyed code for the match and never display the address. Changes can take up to 30 seconds. Earlier counts stay intact.');
  help.className='desk-note';
  form.append(label('IP to mark',target),manual,label('Duration',period),submit);
  panel.append(title,note,history,form,help,status,list,refresh);
  root.append(panel);
  const when=ms=>new Date(ms).toISOString().slice(0,16).replace('T',' ')+' UTC';
  let pending=false;
  function mode(){
    manual.hidden=target.value!=='add';
    input.required=!manual.hidden;
    if(manual.hidden)input.value='';
  }
  mode();
  target.onchange=mode;
  function render(data,action){
    if(!Array.isArray(data?.rules)||typeof data.available!=='boolean')throw Error();
    target.options[0].disabled=!data.available;
    if(!data.available){target.value='add';mode();}
    list.replaceChildren();
    for(const r of data.rules){
      const item=el('li');
      const label=el('div');
      label.append(el('strong','IPv'+r.family+(r.current?' · This connection':'')),
        el('small','Added '+when(r.created)+(r.expires?' · Expires '+when(r.expires):' · Until removed')));
      const remove=button('Remove');
      remove.setAttribute('aria-label','Remove IPv'+r.family+' rule added '+when(r.created));
      remove.onclick=()=>load({action:'remove',id:r.id});
      item.append(label,remove);
      list.append(item);
    }
    list.hidden=!list.childElementCount;
    const changed=action==='remove'?'Rule removed. ':action?'Rule saved. ':'';
    status.textContent=changed+(!data.rules.length?'No active IP rules.':
      !data.available?'Unable to check this connection.':
      data.rules.some(r=>r.current)?'This IP is marked as yours for every browser.':'This connection does not match an active IP rule.');
  }
  async function load(change=null){
    if(pending||session.signal.aborted)return;
    pending=true;
    status.textContent=change?'Updating IP rules…':'Checking IP rules…';
    const controls=()=>root.querySelectorAll('button,input,select');
    controls().forEach(control=>control.disabled=true);
    try{
      const data=await request('/admin/ip-exclusions',session,
        change?{method:'POST',body:JSON.stringify(change)}:{});
      if(!session.signal.aborted)render(data,change?.action);
    }catch(e){
      if(session.signal.aborted)return;
      if([401,403].includes(e.status))return session.lock();
      list.replaceChildren();
      status.textContent=e.status===400?'Enter one complete IPv4 or IPv6 address without a port or range.':
        'Could not confirm the IP rules. Refresh to check the current settings.';
    }finally{
      pending=false;
      controls().forEach(control=>control.disabled=false);
    }
  }
  panel.ontoggle=()=>{if(panel.open)load();else input.value='';};
  refresh.onclick=()=>load();
  form.onsubmit=event=>{
    event.preventDefault();
    const change={action:target.value,days:Number(period.value)};
    if(target.value==='add'){change.address=input.value.trim();input.value='';}
    load(change);
  };
  session.signal.addEventListener('abort',()=>{input.value='';root.replaceChildren();},{once:true});
}
