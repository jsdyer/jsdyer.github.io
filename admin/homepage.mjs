import {privateRequest} from './stats.mjs';

const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString('en-CA');
const date = value => new Date(value).toLocaleString('en-CA', {dateStyle:'medium', timeStyle:'short'});
const total = counts => Object.values(counts).reduce((a,b) => a+b, 0);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function field(title, attrs) {
  const label = el('label', title);
  const input = Object.assign(el('input'), attrs);
  label.append(input);
  return label;
}
function tell(node, text) {
  node.textContent = text;
  node.focus();
}
function allowedLink(value) {
  if (!/^(?:\/(?!\/)|https:\/\/(?:coolcode\.ca|funapps\.ca)(?:[/?#]|$))/i.test(value) || /[\\\s]/.test(value)) return false;
  try {
    const u = new URL(value, 'https://coolcode.ca');
    return !u.username && !u.password && ['https://coolcode.ca','https://funapps.ca'].includes(u.origin);
  } catch { return false; }
}

export function initializeHomepage(session) {
  const panel = $('homepage-panel'), editor = $('home-edit'), status = $('home-status');
  const refresh = $('home-refresh'), settings = $('home-settings'), question = $('home-question');
  const dirty = new Set();
  const cards = new Map();
  let active = null, previousSettings, busy = false;
  for (let i=1; i<=3; i++) {
    const row = el('div', undefined, 'home-links');
    row.append(field('Link '+i+' title', {name:'title'+i,maxLength:70}),
      field('Link '+i+' destination', {name:'url'+i,maxLength:500,spellcheck:false}));
    $('home-links').append(row);
  }
  editor.addEventListener('input', event => {
    const form = event.target.form;
    if (!form || event.target.readOnly) return;
    if (form !== question) dirty.add(form);
    form.querySelector('[role=status]').textContent = '';
  });
  function resultCard(poll) {
    const form = el('form'), online = total(poll.counts), manual = total(poll.manual), votes = online + manual;
    const period = 'Opened '+date(poll.created)+(poll.closed ? ' · Closed '+date(poll.closed) : ' · Voting open');
    const headline = fmt(votes)+' total · '+fmt(online)+' online · '+fmt(manual)+' entered by hand';
    const lines = [poll.title,period,headline,''];
    form.append(el('h4',poll.title),el('p',period,'desk-note'),el('strong',headline),
      el('p','For responses received elsewhere, enter the full count for each answer. Saving replaces the previous hand-entered counts. Online votes stay separate.'));
    const inputs = {};
    for (const option of poll.options) {
      const n = poll.counts[option.id], extra = poll.manual[option.id], combined = n+extra;
      const share = votes ? Math.round(combined*1000/votes)/10 : 0;
      const line = fmt(combined)+' ('+share+'%) · '+fmt(n)+' online · '+fmt(extra)+' entered by hand';
      lines.push(option.label+' — '+line);
      const row = el('div',undefined,'home-row'), result = el('div');
      const meter = Object.assign(el('meter'),{max:votes || 1,value:combined});
      meter.setAttribute('aria-hidden','true');
      result.append(el('strong',option.label),meter,el('span',line));
      const label = field('Entered by hand',{type:'number',min:'0',max:'1000000',step:'1',required:true,value:String(extra)});
      const input = label.querySelector('input');
      input.setAttribute('aria-label','Entered by hand for '+option.label);
      inputs[option.id] = input;
      row.append(result,label);
      form.append(row);
    }
    const actions = el('div',undefined,'actions');
    actions.append(el('button','Save hand-entered counts'));
    if (!poll.closed) {
      const close = el('button','Close voting','home-secondary');
      close.type='button';
      close.onclick = () => {
        if (dirty.has(form)) return tell(message,'Save your count edits or refresh to discard them before closing voting.');
        if (confirm('Close voting on “'+poll.title+'”? Results will stay in Past polls.')) {
          request({action:'close',poll:poll.poll},message);
        }
      };
      actions.append(close);
    }
    const message = el('p');
    message.setAttribute('role','status');
    message.tabIndex=-1;
    const summary = el('details'), copy = el('textarea');
    copy.readOnly=true;
    copy.rows=Math.min(14,lines.length+2);
    copy.value=lines.join('\n');
    copy.setAttribute('aria-label','Saved results for '+poll.title);
    copy.onfocus=()=>copy.select();
    summary.append(el('summary','Results to copy'),copy);
    form.append(actions,message,summary);
    form.onsubmit = event => {
      event.preventDefault();
      const manual = Object.fromEntries(Object.entries(inputs).map(([id,input])=>[id,input.valueAsNumber]));
      request({action:'manual',poll:poll.poll,manual,previous:poll.manual},message);
    };
    return form;
  }
  function render(data, change) {
    if (!Array.isArray(data?.polls) || !Array.isArray(data.settings?.links)) throw Error();
    const open = new Set([...$('home-archive').querySelectorAll('details[open]')].map(node=>node.dataset.poll));
    if (change?.action==='close') open.add(change.poll);
    const current = $('home-current'), archive = $('home-archive');
    current.replaceChildren();
    archive.replaceChildren();
    active = null;
    let past = 0;
    for (const poll of data.polls) {
      let card = cards.get(poll.poll);
      // Saving one form must not erase a draft elsewhere or replace its conflict check.
      if (!dirty.has(card)) {
        card = resultCard(poll);
        cards.set(poll.poll,card);
      }
      if (poll.closed && dirty.has(card)) {
        card.querySelector('.home-secondary')?.remove();
        card.querySelector('[role=status]').textContent='Your draft counts are still here. Save them to update this closed poll.';
      }
      if (!poll.closed) {
        active = poll.poll;
        current.append(card);
      } else {
        past++;
        const entry = el('details');
        entry.dataset.poll=poll.poll;
        entry.open=open.has(poll.poll);
        entry.append(el('summary',poll.title+' · '+fmt(total(poll.counts)+total(poll.manual))+' total · Closed '+date(poll.closed)),card);
        archive.append(entry);
      }
    }
    if (!active) current.append(el('p','Voting is closed. Start a new poll to invite responses.'));
    if (!past) archive.append(el('p','Closed questions and their results will appear here.'));
    $('home-history').querySelector('summary').textContent='Past polls ('+past+')';
    if (!dirty.has(settings)) {
      previousSettings=data.settings;
      settings.elements.announcement.value=data.settings.announcement;
      for (let i=1;i<=3;i++) {
        const link=data.settings.links[i-1];
        settings.elements['title'+i].value=link?.title || '';
        settings.elements['url'+i].value=link?.url || '';
      }
    }
    editor.hidden=false;
  }
  async function request(change, target=status) {
    if (busy || session.signal.aborted) return;
    busy=refresh.disabled=editor.disabled=true;
    target.textContent=change ? 'Saving…' : 'Loading homepage…';
    try {
      const data=await privateRequest('/admin/homepage',session,change ? {method:'POST',body:JSON.stringify(change)} : {});
      if (session.signal.aborted) return;
      if (!change) dirty.clear();
      if (change?.action==='settings') dirty.delete(settings);
      if (change?.action==='manual') dirty.delete(cards.get(change.poll));
      render(data,change);
      status.textContent='Results checked '+date(Date.now())+'.';
      if (!change) return;
      if (change.action==='start') {
        question.reset();
        target.textContent='';
        $('home-new').open=false;
        tell(status,'New poll published. Previous results are in Past polls.');
      } else if (change.action==='close') {
        $('home-history').open=true;
        tell(status,'Voting closed. Results are in Past polls.');
      } else if (change.action==='manual') {
        tell(cards.get(change.poll).querySelector('[role=status]'),'Hand-entered counts saved.');
      } else tell(target,'Announcement and links published.');
    } catch (error) {
      if (session.signal.aborted) return;
      if ([401,403].includes(error.status)) return session.lock();
      tell(target,error.status===409 ? 'Another edit was saved first. Copy any drafts, refresh results and settings, then check the latest values.'
        : error.status===400 ? 'Check the text, counts and links before saving again.'
        : change ? 'Could not confirm the change. Refresh and check the saved version before trying again.'
        : 'Could not load homepage settings. Try Refresh results and settings.');
    } finally {
      busy=refresh.disabled=editor.disabled=false;
    }
  }
  question.onsubmit = event => {
    event.preventDefault();
    const target=question.querySelector('[role=status]');
    const title=question.elements.question.value.trim();
    const options=question.elements.answers.value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
    if (!title || options.length<2 || options.length>8 || options.some(s=>s.length>90) ||
      new Set(options.map(s=>s.toLowerCase())).size!==options.length) {
      return tell(target,'Enter a question and 2 to 8 different answers of up to 90 characters each.');
    }
    if (dirty.has(cards.get(active))) return tell(target,'Save the current counts or refresh to discard your edits before starting another poll.');
    if (confirm('Publish “'+title+'” on both homepages?'+(active ? ' This closes the current poll and keeps its results.' : ''))) {
      request({action:'start',previous:active,title,options},target);
    }
  };
  settings.onsubmit = event => {
    event.preventDefault();
    const target=settings.querySelector('[role=status]'), links=[];
    for (let i=1;i<=3;i++) {
      const title=settings.elements['title'+i].value.trim(), url=settings.elements['url'+i].value.trim();
      if (!title && !url) continue;
      if (!title || !allowedLink(url)) return tell(target,'Check link '+i+'. Enter a title and a CoolCode or FunApps destination, or clear both fields.');
      links.push({title,url});
    }
    request({action:'settings',previous:previousSettings,settings:{announcement:settings.elements.announcement.value.trim(),links}},target);
  };
  refresh.onclick=()=>{
    if (!dirty.size || confirm('Replace unsaved count and announcement edits with the latest saved values? Your new question draft will stay.')) request();
  };
  panel.addEventListener('toggle',()=>{if(panel.open && editor.hidden) request();},{signal:session.signal});
}

// V2 has its own draft and conflict check. Loading poll results never replaces it.
export function initializeV2(session,catalog) {
  const panel=$('v2-panel'), form=$('v2-form'), editor=$('v2-editor');
  const status=$('v2-status'), reload=$('v2-reload');
  const defaults={opening:'shopfronts',shortcuts:['copies','oil'],tools:[]};
  const tools=catalog.filter(t=>t.access==='browser');
  let previous, visuals, busy=false, dirty=false;
  function slot(group,index,title,items,value) {
    const row=el('div',undefined,'v2-slot');
    const label=el('label',title), select=el('select'), link=el('a');
    select.id='v2-'+group+'-'+index;
    label.htmlFor=select.id;
    if (group!=='opening') select.add(new Option('Leave blank',''));
    else select.required=true;
    for (const item of items) select.add(new Option(item.title,item.id));
    const known=new Set(items.map(item=>item.id));
    if (value && !known.has(value)) select.add(new Option('Unavailable · '+value,value));
    select.value=value || '';
    link.target='_blank';
    link.rel='noopener';
    function preview() {
      const available=known.has(select.value);
      select.setCustomValidity(select.value && !available ? 'Replace this unavailable selection.' : '');
      link.hidden=!available;
      if (!available) return link.removeAttribute('href');
      const opening = group === 'opening';
      const path = opening && select.value === 'fixed-shopfronts' ? 'shopfronts' : select.value;
      link.href=opening && select.value === 'shopfronts' ? '/' : '/'+encodeURIComponent(path)+'/';
      link.textContent='Open ↗';
      link.setAttribute('aria-label','Open '+select.selectedOptions[0].text+' in a new tab');
    }
    select.onchange=preview;
    preview();
    row.append(label,select,link);
    $('v2-'+group).append(row);
  }
  function render(config) {
    if (!config?.opening || !Array.isArray(config.shortcuts) || !Array.isArray(config.tools)) throw Error();
    for (const group of ['opening','shortcuts','tools']) $('v2-'+group).replaceChildren();
    // Preserve saved defaults without changing the poll API or shortcut IDs.
    const options=[{id:'shopfronts',title:'Shuffle all visuals on each visit'},
      ...visuals.map(item=>item.id==='shopfronts' ? {...item,id:'fixed-shopfronts'} : item)];
    slot('opening',0,'First visual',options,config.opening);
    for (let i=0;i<4;i++) {
      slot('shortcuts',i,'Shortcut '+(i+1),visuals,config.shortcuts[i]);
      slot('tools',i,'Tool '+(i+1),tools,config.tools[i]);
    }
    editor.hidden=false;
  }
  const values=group=>Array.from($('v2-'+group).querySelectorAll('select'),s=>s.value).filter(Boolean);
  async function sync(change) {
    if (busy || session.signal.aborted) return;
    busy=editor.disabled=reload.disabled=true;
    status.textContent=change ? 'Publishing homepage settings…' : 'Loading homepage settings…';
    try {
      const [data,items]=await Promise.all([
        privateRequest('/admin/homepage',session,change ? {method:'POST',body:JSON.stringify(change)} : {}),
        visuals || fetch('/visuals.json',{cache:'no-cache',signal:session.signal}).then(r=>{
          if (!r.ok) throw Error();
          return r.json();
        }),
      ]);
      if (session.signal.aborted) return;
      if (!Array.isArray(items) || !items.length) throw Error();
      const sort=(a,b)=>a.title.localeCompare(b.title,'en-CA');
      visuals=items.sort(sort);
      tools.sort(sort);
      render(data.v2);
      previous=data.v2;
      dirty=false;
      if (change) tell(status,'Homepage settings published. Reload the homepage to see them.');
      else status.textContent='Showing saved homepage settings.';
    } catch (error) {
      if (session.signal.aborted) return;
      if ([401,403].includes(error.status)) return session.lock();
      tell(status,error.status===409 ? 'Another edit was saved first. Your draft is still here. Note your choices, then reload saved homepage settings before editing again.'
        : change ? 'Could not confirm publication. Check the saved homepage settings before trying again.'
        : 'Could not load homepage settings. Try reloading them.');
    } finally {
      busy=editor.disabled=reload.disabled=false;
    }
  }
  form.onchange=()=>{dirty=true; status.textContent='Unpublished homepage changes.';};
  form.onsubmit=event=>{
    event.preventDefault();
    const v2={opening:values('opening')[0],shortcuts:values('shortcuts'),tools:values('tools')};
    for (const group of ['shortcuts','tools']) {
      if (new Set(v2[group]).size!==v2[group].length) return tell(status,'Remove duplicate '+group+' before publishing.');
    }
    if (v2.opening===previous.opening && ['shortcuts','tools'].every(k=>v2[k].join()===previous[k].join())) {
      return tell(status,'These choices already match the saved homepage settings.');
    }
    sync({action:'v2',previous,v2});
  };
  $('v2-defaults').onclick=()=>{
    render(defaults);
    dirty=true;
    status.textContent='Defaults loaded into your draft. Publish to apply them.';
  };
  reload.onclick=()=>{
    if (!dirty || confirm('Replace this homepage draft with the saved settings?')) sync();
  };
  panel.addEventListener('toggle',()=>{if(panel.open && editor.hidden) sync();},{signal:session.signal});
}
