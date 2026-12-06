// Practice ballots for the optional discussion preview only.
(() => {
  'use strict';
  const featured = {
    id:'poll', kind:'Poll', example:true,
    title:'Discuss the current CoolCode poll',
    body:'This discussion is a preview. Vote on the homepage to take part.',
    options:['Open the poll'],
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
    if (poll.id === featured.id) {
      const link = el('a', 'Vote in the community poll →');
      link.href = '/v2/#poll';
      return link;
    }
    const box = el('div', '', 'cc-poll');
    box.dataset.ballot = poll.id;
    box.setAttribute('role','group');
    box.setAttribute('aria-label',poll.title);
    const note = el('p','Preview only. Nobody else sees your choice.', 'cc-poll-note');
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
    const undo = el('button', 'Clear choice', 'cc-poll-undo');
    undo.type = 'button';
    undo.onclick = () => {
      const previous = choices.querySelector('[aria-pressed="true"]');
      vote(poll.id, null);
      previous?.focus();
    };
    box.append(note, choices, status, undo);
    paint(box);
    return box;
  }
  function paint(box) {
    const id = box.dataset.ballot, choice = read(id);
    let picked = false;
    for (const button of box.querySelectorAll('.cc-poll-choices button')) {
      const selected = button.firstElementChild.textContent === choice;
      button.setAttribute('aria-pressed', String(selected));
      button.lastElementChild.textContent = selected ? '✓' : '';
      if (selected) picked = true;
    }
    box.querySelector('.cc-poll-status').textContent =
      (picked ? 'Choose another answer to change your pick.' : 'Pick an answer.') +
      (memory.has(id) ? ' Storage unavailable. This change lasts only on this page.' : '');
    box.querySelector('.cc-poll-undo').hidden = !picked;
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
})();
