// The server owns questions and tallies. A separate random edit key belongs to each ballot.
(() => {
  'use strict';
  const mount = document.querySelector('[data-featured-poll]');
  if (!mount) return;
  const el = (tag, text='', cls='') => {
    const node = document.createElement(tag);
    node.className = cls;
    node.textContent = text;
    return node;
  };
  const button = label => {
    const b = el('button',label);
    b.type = 'button';
    return b;
  };
  const notice = document.getElementById('home-notice');
  function showNotice(settings) {
    if (!notice) return;
    notice.replaceChildren();
    if (settings?.announcement) notice.append(el('p',settings.announcement));
    const nav = el('nav');
    nav.setAttribute('aria-label','Featured links');
    for (const item of settings?.links || []) {
      try {
        const url = new URL(item.url,'https://coolcode.ca/');
        if (!['https://coolcode.ca','https://funapps.ca'].includes(url.origin) || url.username || url.password) continue;
        const link = el('a',item.title);
        link.href = url.href;
        nav.append(link);
      } catch { /* Ignore malformed links. */ }
    }
    if (nav.childElementCount) notice.append(nav);
    notice.hidden = !notice.childElementCount;
  }

  const form = el('form','','cc-live');
  const fields = el('fieldset');
  fields.hidden = true;
  const title = el('legend');
  const rows = el('div','','cc-results');
  const total = el('strong','','cc-total');
  const breakdown = el('small');
  const instruction = el('p','Choose one answer. Everyone can see the totals.');
  const actions = el('div','','cc-actions');
  const send = button('Vote'), undo = button('Withdraw vote'), reload = button('Refresh results');
  send.type = 'submit';
  actions.append(send,undo);
  fields.append(title,instruction,rows,total,breakdown,actions);
  const status = el('p','Loading poll…','cc-poll-status');
  status.setAttribute('role','status');
  const privacy = el('small','No account needed. A random key lets you change or withdraw your vote on this device.');
  privacy.hidden = true;
  form.append(fields,status,reload,privacy);
  mount.append(form);
  if (document.getElementById('discuss-view')) {
    const link = el('a','Discuss this poll →');
    link.href = '/community/#thread-poll';
    mount.append(link);
  }

  let current = null, busy = false, temporary = false;
  const keys = new Map();
  function keyFor(id, create) {
    const name = 'coolcode:ballot:' + id;
    let key = keys.get(id);
    try { key = localStorage.getItem(name) || key; } catch { temporary = true; }
    if (!key && create) {
      key = crypto.randomUUID();
      try { localStorage.setItem(name,key); } catch { temporary = true; }
    }
    if (key) keys.set(id,key);
    return key;
  }
  async function request(payload) {
    const {SERVICE} = await import('/assets/service.mjs?v=api-1');
    const url = new URL('/poll',SERVICE);
    if (url.protocol !== 'https:') throw new Error();
    const response = await fetch(url,{
      credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(12000),
      ...(payload && {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}),
    });
    if (!response.ok) throw Object.assign(new Error(),{status:response.status});
    return response.json();
  }
  // The shared copy contains only public settings and tallies. A deliberate
  // refresh and every private ballot read or edit go to the Worker directly.
  async function initialResults() {
    try {
      const response = await fetch('https://intake.coolcode.ca/poll',{
        credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',
        redirect:'error',signal:AbortSignal.timeout(5000),
      });
      if (response.ok) {
        const data = await response.json();
        if (data?.active === null || (valid(data?.active) && !data.active.closed &&
            !Object.hasOwn(data.active,'choice'))) return data;
      }
    } catch { /* Use the original route if the VPS is offline or upgrading. */ }
    return request();
  }
  function valid(poll) {
    const count = n => Number.isSafeInteger(n) && n >= 0;
    return poll && typeof poll.poll === 'string' && poll.title && Array.isArray(poll.options) &&
      poll.options.length >= 2 && poll.options.every(o => o.label && count(poll.counts?.[o.id]) && count(poll.manual?.[o.id]));
  }
  // Give the launch question concrete examples without changing later admin questions.
  const examples = new Map([
    ['prices','Price Atlas'], ['inspections','Inspection Trail'], ['permits','Langley Changes'],
    ['waits','Wait Atlas'], ['history','Forgotten Places'],
  ]);
  const more = el('a','Have another idea? Email Jeffrey');
  more.href = 'mailto:jeffrey@coolcode.ca?subject=CoolCode%20tool%20idea';
  fields.append(more);
  const fmt = n => n.toLocaleString('en-CA');
  function render(poll) {
    if (!valid(poll) || poll.closed) throw new Error();
    current = poll;
    title.textContent = poll.title;
    more.hidden = poll.poll !== 'expand-1';
    const sum = counts => poll.options.reduce((n,o)=>n+counts[o.id],0);
    const online = sum(poll.counts), manual = sum(poll.manual), n = online + manual;
    total.textContent = n ? fmt(n) + (n===1 ? ' vote' : ' votes') : 'No votes yet';
    breakdown.textContent = manual ? fmt(online)+' online · '+fmt(manual)+' added by Jeffrey from other responses' : '';
    rows.replaceChildren();
    for (const {id,label} of poll.options) {
      const votes = poll.counts[id] + poll.manual[id];
      const share = n ? 100 * votes / n : 0;
      const line = el('label');
      const radio = el('input');
      radio.type = 'radio';
      radio.name = 'answer';
      radio.value = id;
      radio.checked = poll.choice === id;
      radio.required = true;
      const name = el('span',label);
      if (poll.poll === 'expand-1' && examples.has(id)) name.append(el('small',examples.get(id)));
      if (manual) name.append(el('small',fmt(poll.counts[id])+' online · '+fmt(poll.manual[id])+' entered by hand'));
      if (radio.checked) name.append(el('small','Your vote'));
      const value = el('b',n ? fmt(votes)+' · '+Math.round(share)+'%' : '—');
      const track = el('span','','cc-track');
      const bar = el('span');
      bar.style.width = share+'%';
      track.append(bar);
      line.append(radio,name,value,track);
      rows.append(line);
    }
    send.textContent = poll.choice ? 'Change vote' : 'Vote';
    undo.hidden = !poll.choice;
    fields.hidden = false;
    privacy.hidden = false;
  }
  async function update(choice, fresh=false) {
    if (busy) return;
    busy = fields.disabled = reload.disabled = true;
    const writing = choice !== undefined;
    status.textContent = writing ? 'Saving…' : 'Loading poll…';
    try {
      if (writing) {
        const result = await request({poll:current.poll,token:keyFor(current.poll,true),choice});
        if (result.poll !== current.poll || result.choice !== choice) throw new Error();
        render(result);
        status.textContent = choice ? 'Your vote is included in the results.' : 'Your vote has been withdrawn.';
      } else {
        const {active,settings,v2,ageSeconds} = await (fresh ? request() : initialResults());
        const age = ageSeconds >= 300 ? 'Last saved results from '+Math.floor(ageSeconds/60)+' minutes ago. Refresh for current results.' :
          Number.isFinite(ageSeconds) ? 'Results can be up to five minutes old.' : '';
        if (v2 && document.getElementById('v2-picks')) {
          window.coolCodeV2Settings = v2;
          window.dispatchEvent(new CustomEvent('coolcode:v2-settings',{detail:v2}));
        }
        showNotice(settings);
        if (active === null) {
          current = null;
          rows.replaceChildren();
          total.textContent = '';
          fields.hidden = privacy.hidden = true;
          status.textContent = ('Voting is closed. '+age).trim();
          return;
        }
        if (!valid(active)) throw new Error();
        const token = keyFor(active.poll,false);
        const result = token ? await request({poll:active.poll,token}) : active;
        if (result.poll !== active.poll) throw new Error();
        render(result);
        status.textContent = token ? '' : age;
      }
      if (temporary) privacy.textContent = 'Your vote counts, but this browser cannot save the key. You can edit it only while this page stays open.';
    } catch (error) {
      status.textContent = error.status === 429 ? 'Too many requests. Please wait a few minutes and try again.' :
        error.status === 409 ? 'The poll changed. Refresh results for the current question.' :
        writing ? 'The change could not be confirmed. Refresh results before trying again.' :
        current ? 'Could not refresh. These are the last results received.' : 'Poll unavailable. Please try again.';
    } finally {
      busy = fields.disabled = reload.disabled = false;
    }
  }
  form.onsubmit = event => {
    event.preventDefault();
    const answer = rows.querySelector(':checked');
    if (answer && current) update(answer.value);
  };
  undo.onclick = () => update(null);
  reload.onclick = () => update(undefined,true);
  addEventListener('pageshow',event => { if (event.persisted) update(); });
  update();
})();
