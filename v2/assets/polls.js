// Preview ballots stay separate from thread drafts so the homepage can vote
// without reading, rewriting or invalidating the open discussion board.
(() => {
  'use strict';
  const featured = {
    id:'poll', kind:'Poll', example:true, attachment:'view:desktop',
    title:'What do you miss most about the early web?',
    body:'Which part would you bring back? Pick one and tell us about a site you remember.',
    options:['Personal homepages', 'Webrings and link pages', 'Message boards', 'Tiny animated buttons'],
  };
  const prefix = 'coolcode:v2:poll:';
  const memory = new Map();
  function read(id) {
    if (memory.has(id)) return memory.get(id);
    try { return localStorage.getItem(prefix + id); }
    catch { return null; }
  }
  function vote(id, option) {
    try {
      if (option === null) localStorage.removeItem(prefix + id);
      else localStorage.setItem(prefix + id, option);
      memory.delete(id);
    } catch { memory.set(id, option); }
    refresh(id);
  }
  function reset(ids) {
    for (const id of ids) vote(id, null);
  }
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  function ballot(poll) {
    const box = el('div', '', 'cc-poll');
    box.dataset.ballot = poll.id;
    box.setAttribute('role','group');
    box.setAttribute('aria-label',poll.title);
    const note = el('p','Preview · One vote in this browser only.', 'cc-poll-note');
    const choices = el('div', '', 'cc-poll-choices');
    for (const option of poll.options) {
      const button = el('button');
      button.type = 'button';
      button.append(el('span', option), el('b'));
      button.onclick = () => vote(poll.id, option);
      choices.append(button);
    }
    const status = el('p', '', 'cc-poll-status');
    status.setAttribute('role','status');
    const undo = el('button', 'Withdraw vote', 'cc-poll-undo');
    undo.type = 'button';
    undo.onclick = () => {
      const previous = choices.querySelector('[aria-pressed="true"]');
      vote(poll.id, null);
      previous?.focus();
    };
    box.append(note, choices, status, undo);
    if (poll.id === featured.id) {
      note.textContent = 'Your choice stays in this browser. To let Jeffrey know, you can email it after voting.';
      box.append(el('a', 'Share my pick by email', 'cc-poll-email'));
    }
    paint(box);
    return box;
  }
  function paint(box) {
    const id = box.dataset.ballot, choice = read(id);
    let picked = false;
    for (const button of box.querySelectorAll('.cc-poll-choices button')) {
      const selected = button.firstElementChild.textContent === choice;
      button.setAttribute('aria-pressed', String(selected));
      button.lastElementChild.textContent = selected ? '✓ 1' : '0';
      if (selected) picked = true;
    }
    box.querySelector('.cc-poll-status').textContent =
      (picked ? '1 local vote. Pick another to change it.' : '0 local votes. Pick an answer.') +
      (memory.has(id) ? ' Storage unavailable. This change lasts only on this page.' : '');
    box.querySelector('.cc-poll-undo').hidden = !picked;
    const email = box.querySelector('.cc-poll-email');
    if (email) {
      email.hidden = !picked;
      if (picked) email.href = 'mailto:jeffrey@coolcode.ca?subject=CoolCode%20poll&body=' +
        encodeURIComponent('My pick for CoolCode is ' + choice + '.');
      else email.removeAttribute('href');
    }
  }
  function refresh(id) {
    for (const box of document.querySelectorAll('[data-ballot]')) {
      if (!id || box.dataset.ballot === id) paint(box);
    }
  }
  addEventListener('storage', event => {
    if (!event.key || event.key.startsWith(prefix)) refresh();
  });
  addEventListener('pageshow', () => refresh());
  window.coolCodePolls = {featured, ballot, reset};
  for (const mount of document.querySelectorAll('[data-featured-poll]')) {
    mount.append(el('p', featured.title, 'cc-poll-title'), ballot(featured));
    if (document.getElementById('discuss-view')) {
      const link = el('a', 'Discuss this poll →', 'cc-poll-discuss');
      link.href = '/v2/community/#thread-poll';
      mount.append(link);
    }
  }
})();
