// Day-based rotation stays still while someone is reading. The button cycles the whole list.
(() => {
  const list = document.getElementById('example-questions');
  const more = document.getElementById('more-questions');
  const items = [...list.children];
  let start = (Math.floor(Date.now() / 86400000) * 4) % items.length;
  function show() {
    const ordered = items.slice(start).concat(items.slice(0, start));
    ordered.forEach((item, i) => { item.hidden = i >= 4; });
    list.replaceChildren(...ordered);
  }
  if (items.length > 4) {
    show();
    more.hidden = false;
    more.addEventListener('click', () => { start = (start + 4) % items.length; show(); });
  }
  // A fragment can arrive before the collapsed terminal example is opened.
  function reveal() {
    if (location.hash === '#run' || location.hash === '#get-started') {
      const example = document.getElementById('run');
      example.open = true;
      example.scrollIntoView();
    }
  }
  addEventListener('hashchange', reveal);
  reveal();
})();
