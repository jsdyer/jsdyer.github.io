// Read the preference before first paint. This setting belongs only to the V2 preview.
(() => {
  const root = document.documentElement;
  const key = 'coolcode:v2:mode';
  const colours = {light:'#f7f7f1', dark:'#101d20', classic:'#006d73'};
  let picker;

  function display(value) {
    const mode = Object.hasOwn(colours, value) ? value : 'light';
    root.dataset.mode = mode;
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', colours[mode]);
    for (const button of picker?.children || []) {
      button.setAttribute('aria-pressed', String(button.value === mode));
    }
  }

  function restore() {
    try { display(localStorage.getItem(key)); }
    catch { display(root.dataset.mode); }
  }

  function mount() {
    const mast = document.querySelector('.mast');
    if (!mast || mast.querySelector('.mode-picker')) return;
    picker = document.createElement('div');
    picker.className = 'mode-picker';
    picker.setAttribute('role', 'group');
    picker.setAttribute('aria-label', 'Colour and layout');
    for (const mode of Object.keys(colours)) {
      const button = document.createElement('button');
      button.type = 'button';
      button.value = mode;
      button.textContent = mode[0].toUpperCase() + mode.slice(1);
      button.title = button.textContent;
      button.addEventListener('click', () => {
        display(mode);
        try { localStorage.setItem(key, mode); }
        catch { /* The current page still works if storage is disabled. */ }
      });
      picker.append(button);
    }
    mast.append(picker);
    display(root.dataset.mode);
  }

  const address = new URL(location.href);
  const requested = address.searchParams.get('mode');
  if (Object.hasOwn(colours, requested)) {
    display(requested);
    try { localStorage.setItem(key, requested); } catch { /* Page-only choice. */ }
    address.searchParams.delete('mode');
    history.replaceState(history.state, '', address);
  } else restore();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, {once:true});
  else mount();
  addEventListener('storage', event => {
    if (event.key === key || event.key === null) restore();
  });
  addEventListener('pageshow', event => { if (event.persisted) restore(); });
})();
