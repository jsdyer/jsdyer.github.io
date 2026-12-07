(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const items = JSON.parse($('items').textContent);
  const key = 'coolcode:v2:community:1';
  const examples = [
    ['ice', 'Question', 'What changed between the two Dettah ice road seasons?',
      'Which date accounts for most of the extra time in the second season? I’d love to compare other crossings too.', 'fact:winterroads-dettah-rebound'],
    ['street', 'Tool idea', 'Could we follow one Halifax shop through several directories?',
      'Pick a shop window, then step through each year to see when the business name or address changed. Which block would you start with?', 'view:shopfronts'],
    ['dial', 'Discovery', 'Ottawa and Halifax went online exactly 500 days apart',
      'The network histories give two different opening milestones. What do you remember about getting online in your town?', 'fact:internet-opening-gap'],
    ['mail', 'Question', 'Which Springfield did the letter go to?',
      'The July 1874 directory lists six Springfield entries. How would you narrow down an envelope with an incomplete address?', 'fact:postmarks-springfields'],
    ['lake', 'Tool idea', 'Put two lake profiles side by side',
      'Could we line up oxygen readings by depth and flag samples taken in different months? That would help when comparing Lake Banook with Kearney Lake.', 'view:lakes'],
  ].map(([id, kind, title, body, attachment]) => ({id, kind, title, body, attachment, example:true}));
  const polls = window.coolCodePolls;
  examples.unshift(polls.featured);
  const empty = () => ({posts:[], replies:{}, saved:[], votes:[], nickname:""});
  let state = empty(), snapshot = null;
  const warn = () => {
    $('privacy').textContent = 'Browser storage is unavailable or full. Changes may last only until you leave this page. Nothing is sent. Avoid sensitive information.';
  };
  try {
    snapshot = localStorage.getItem(key);
    const previous = JSON.parse(snapshot);
    if (previous) {
      state = {...empty(), ...previous};
      // Earlier previews stored only reply text. Preserve the original posts.
      for (const [id, list] of Object.entries(state.replies)) {
        state.replies[id] = list.map(reply => typeof reply === 'string' ? {body:reply} : reply);
      }
    }
  } catch { warn(); }
  function persist() {
    try {
      if (localStorage.getItem(key) !== snapshot) {
        $('privacy').textContent = 'This board changed in another tab. Copy any new text, then reload. Changes in this tab are no longer saved.';
        $('privacy').scrollIntoView({block:'center'});
        return;
      }
      const next = JSON.stringify(state);
      localStorage.setItem(key, next);
      snapshot = next;
    } catch { warn(); }
  }
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function button(text, action) {
    const node = el('button', text);
    node.type = 'button';
    node.addEventListener('click', action);
    return node;
  }
  const normal = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const words = s => normal(s).split(/\s+/).filter(Boolean);
  const matches = (text, query) => query.every(word => normal(text).includes(word));
  const posts = () => [...state.posts, ...examples];
  const dialog = document.querySelector('dialog');
  const attachment = $('attachment');
  const groups = [['view','Homepage visuals'], ['tool','Tools'], ['fact','Facts and evidence']];
  const choices = Object.entries(items).sort((a,b) => a[1][0].localeCompare(b[1][0], 'en-CA'));
  function hint() {
    const item = items[attachment.value];
    $('hint').textContent = item ? item[2] || item[0] :
      attachment.options.length === 1 ? 'No matches. Try a shorter name.' : 'Choose an item to include its link.';
  }
  function fillChoices(selected) {
    const query = words($('lookup').value);
    attachment.replaceChildren(new Option('No attachment', ''));
    for (const [type,label] of groups) {
      const group = el('optgroup');
      group.label = label;
      for (const [id,[name,,fact]] of choices) {
        if (id.startsWith(type + ':') && matches([name, fact].join(' '), query)) group.append(new Option(name, id));
      }
      if (group.children.length) attachment.append(group);
    }
    attachment.value = selected;
    if (attachment.selectedIndex < 0) attachment.selectedIndex = 0;
    hint();
  }
  $('lookup').oninput = () => fillChoices(attachment.value);
  attachment.onchange = hint;
  const choicesInput = $('poll-options');
  function setKind() {
    const poll = $('kind').value === 'Poll';
    $('subject-label').textContent = poll ? 'Poll question' : 'Title';
    $('message-label').textContent = poll ? 'Add context (optional)' : 'What would you like to discuss?';
    $('message').required = !poll;
    $('message').setCustomValidity('');
    $('poll-options-label').hidden = choicesInput.disabled = !poll;
    choicesInput.required = poll;
    choicesInput.setCustomValidity('');
  }
  $('kind').onchange = setKind;
  choicesInput.oninput = () => choicesInput.setCustomValidity('');
  function compose(post = null, link = '', kind = 'Question') {
    $('compose').reset();
    for (const id of ['subject','message']) $(id).setCustomValidity('');
    $('compose').dataset.edit = post?.id || '';
    $('compose-title').textContent = post ? 'Edit discussion' : 'Start a discussion';
    $('author').value = post ? post.author || '' : state.nickname;
    $('subject').value = post?.title || '';
    $('kind').value = post?.kind || kind;
    choicesInput.value = (post?.options || []).join('\n');
    setKind();
    $('message').value = post?.body || '';
    fillChoices(post?.attachment || link);
    dialog.showModal();
    dialog.scrollTop = 0;
  }
  $('cancel').onclick = () => dialog.close();
  $('start').onclick = () => compose();
  $('start-poll').onclick = () => compose(null, '', 'Poll');
  function required(input) {
    input.setCustomValidity(input.value.trim() ? '' : 'Enter some text.');
    input.oninput = () => input.setCustomValidity('');
    return input.reportValidity();
  }
  $('compose').onsubmit = event => {
    event.preventDefault();
    const poll = $('kind').value === 'Poll';
    if (!required($('subject')) || (!poll && !required($('message')))) return;
    const options = poll ? choicesInput.value.split('\n').map(s => s.trim()).filter(Boolean) : [];
    if (poll) {
      const unique = new Set(options.map(s => s.normalize('NFC').toLowerCase()));
      if (options.length < 2 || options.length > 6 || options.some(s => s.length > 80) || unique.size !== options.length) {
        choicesInput.setCustomValidity('Enter 2 to 6 different choices, each up to 80 characters.');
        choicesInput.reportValidity();
        return;
      }
    }
    const old = state.posts.find(p => p.id === $('compose').dataset.edit);
    const post = old || {id:crypto.randomUUID(), created:new Date().toISOString()};
    if (old?.options?.length && (old.title !== $('subject').value.trim() ||
        JSON.stringify(old.options) !== JSON.stringify(options))) polls.reset([old.id]);
    post.options = options;
    post.author = $('author').value.trim();
    if (!old) state.nickname = post.author;
    Object.assign(post, {title:$('subject').value.trim(), body:$('message').value.trim(),
      kind:$('kind').value, attachment:attachment.value});
    if (!old) state.posts.unshift(post);
    if (post.kind !== 'Tool idea') state.votes = state.votes.filter(id => id !== post.id);
    persist();
    dialog.close();
    render();
    openPost(post.id);
  };

  function toggle(post, field, off, on) {
    const control = button('', () => {
      const list = state[field], i = list.indexOf(post.id);
      if (i < 0) list.push(post.id);
      else list.splice(i,1);
      persist();
      label();
      filter();
      if (control.closest('details').hidden) $('filter').focus();
    });
    function label() {
      const active = state[field].includes(post.id);
      control.textContent = active ? on : off;
      control.setAttribute('aria-pressed', String(active));
    }
    label();
    return control;
  }
  function byline(entry) {
    const line = el('span', '', 'byline');
    line.append(el('bdi', entry.author || 'Guest'), el('span', 'Guest post', 'guest-mark'));
    if (entry.created) {
      const time = el('time', new Date(entry.created).toLocaleString('en-CA', {
        dateStyle:'medium', timeStyle:'short'
      }));
      time.dateTime = entry.created;
      line.append(time);
    }
    return line;
  }
  function thread(post) {
    const panel = el('details');
    panel.id = 'thread-' + post.id;
    const summary = el('summary');
    const labels = el('span', null, 'labels');
    labels.append(el('span', post.kind, 'tag'), el('span', post.example ? 'Example' : 'Your preview'));
    const item = items[post.attachment];
    if (item) labels.append(el('span', item[0].split(' · ')[0]));
    const count = el('span', '', 'count');
    summary.append(labels, el('strong', post.title));
    if (!post.example) summary.append(byline(post));
    summary.append(count);
    const content = el('div', '', 'content-body');
    if (post.body) content.append(el('p', post.body, 'message'));
    if (post.options?.length) content.append(polls.ballot(post));
    if (item) {
      const source = el('div', '', 'source');
      const link = el('a', item[0] + ' →');
      link.href = item[1];
      if (item[2]) source.append(el('p', item[2]));
      source.append(link);
      content.append(source);
    }
    const actions = el('div', '', 'actions');
    actions.append(toggle(post,'saved','Save thread','Unsave thread'));
    if (post.kind === 'Tool idea') actions.append(toggle(post,'votes','Vote for idea','Remove vote'));
    if (!post.example) {
      actions.append(button('Edit', () => compose(post)), button('Delete', () => {
        if (!confirm('Delete this discussion and its replies from this preview?')) return;
        state.posts = state.posts.filter(p => p !== post);
        delete state.replies[post.id];
        if (post.options?.length) polls.reset([post.id]);
        for (const field of ['saved','votes']) state[field] = state[field].filter(id => id !== post.id);
        persist();
        render();
        $('heading').focus();
      }));
    }
    const replies = el('div');
    function showReplies() {
      const list = state.replies[post.id] || [];
      count.textContent = list.length + (list.length === 1 ? ' reply' : ' replies');
      replies.replaceChildren();
      list.forEach((reply,i) => {
        const row = el('div', '', 'reply');
        row.append(byline(reply), el('p',reply.body,'message'), button('Delete reply', () => {
          if (!confirm('Delete this reply?')) return;
          list.splice(i,1);
          persist();
          showReplies();
          summary.focus();
          filter();
        }));
        replies.append(row);
      });
    }
    showReplies();
    const form = el('form'), label = el('label','Add a reply in this browser'), input = el('textarea');
    input.required = true;
    input.maxLength = 2000;
    input.rows = 3;
    label.append(input);
    const nameLabel = el('label','Display name (optional)');
    const name = el('input', '', 'reply-name');
    name.maxLength = 40;
    name.autocomplete = 'off';
    name.placeholder = 'Guest';
    name.defaultValue = state.nickname;
    nameLabel.append(name);
    form.append(nameLabel, el('p','Pick any nickname. Others can use the same name. This browser remembers your latest choice.', 'name-help'),
      label, el('button','Save reply','primary'));
    form.onsubmit = event => {
      event.preventDefault();
      if (!required(input)) return;
      state.nickname = name.value.trim();
      (state.replies[post.id] ||= []).push({
        author:state.nickname, body:input.value.trim(), created:new Date().toISOString()
      });
      // Keep a name someone has already typed in a different reply form.
      for (const other of document.querySelectorAll('.reply-name')) {
        if (other === name || other.value === other.defaultValue) {
          other.defaultValue = other.value = state.nickname;
        }
      }
      persist();
      input.value = '';
      showReplies();
      replies.lastElementChild.scrollIntoView({block:'nearest'});
    };
    content.append(actions, replies, form);
    panel.append(summary, content);
    return panel;
  }
  function filter() {
    const kind = $('filter').value, query = words($('search').value);
    let count = 0;
    for (const post of posts()) {
      const include = !kind || kind === post.kind || (kind === 'Saved' && state.saved.includes(post.id)) ||
        (kind === 'Mine' && !post.example);
      const replies = (state.replies[post.id] || []).flatMap(reply => [reply.author || 'Guest', reply.body]);
      const text = [post.title,post.body,post.kind,post.example ? '' : post.author || 'Guest',
        ...(post.options || []),...(items[post.attachment] || []),...replies];
      const visible = include && matches(text.join(' '), query);
      $('thread-' + post.id).hidden = !visible;
      if (visible) count++;
    }
    $('status').textContent = count ? count + (count === 1 ? ' discussion' : ' discussions') + ' · Select a title to read or reply.'
      : 'No discussions match. Try another filter or start a discussion.';
  }
  function render() {
    $('threads').replaceChildren(...posts().map(thread));
    filter();
  }
  function openPost(id) {
    $('filter').value = $('search').value = '';
    filter();
    const panel = $('thread-' + id);
    panel.open = true;
    panel.querySelector('summary').focus();
    panel.scrollIntoView({block:'start'});
  }
  $('search').oninput = $('filter').onchange = filter;
  $('join').onclick = () => openPost('ice');
  $('clear').onclick = () => {
    if (!confirm('Remove your remembered name, preview discussions, replies, saved threads and votes from this browser?')) return;
    polls.reset(posts().filter(post => post.options?.length).map(post => post.id));
    state = empty();
    $('compose').reset();
    try { localStorage.removeItem(key); snapshot = null; } catch { warn(); }
    $('search').value = $('filter').value = '';
    render();
    $('heading').focus();
  };
  render();
  for (const id of ['start','start-poll','join','board']) $(id).hidden = false;
  const openFeatured = () => {
    if (location.hash === '#thread-poll') openPost(polls.featured.id);
  };
  addEventListener('hashchange', openFeatured);
  openFeatured();
  const view = 'view:' + new URLSearchParams(location.search).get('view');
  if (items[view]) {
    history.replaceState(null, '', location.pathname);
    compose(null, view);
  }
})();
