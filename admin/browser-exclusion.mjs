// Keep the existing owner preference. The counter now marks visits for a report filter.
const key = 'coolcode:exclude-browser';

export function initializeBrowserExclusion(signal) {
  const box = document.getElementById('exclude-browser');
  const status = document.getElementById('exclude-browser-status');

  try {
    if (localStorage.getItem('coolcode:exclude-ai') === '1') {
      const note = document.createElement('p');
      note.className = 'desk-note';
      note.textContent = 'Signing in excludes this browser from new AI discovery counts, even after sign-out. The setting below controls Growth separately.';
      status.before(note);
    }
  } catch { /* The status below also explains unavailable storage. */ }

  function refresh(requested) {
    try {
      box.checked = localStorage.getItem(key) === '1';
      box.disabled = box.indeterminate = false;
    } catch {
      box.disabled = box.indeterminate = true;
      status.textContent = 'Cannot check this setting. Allow site storage and reload Admin.';
      return;
    }
    if (requested !== undefined && requested !== box.checked) {
      status.textContent = 'Could not save this change. Check site storage and try again.';
    } else if (navigator.globalPrivacyControl === true || navigator.doNotTrack === '1' || window.doNotTrack === '1') {
      status.textContent = 'A browser privacy signal prevents counting, even when marked.';
    } else if (box.checked) {
      status.textContent = 'New visits still count. Choose “Hide my traffic” in Growth to filter them out.';
    } else {
      status.textContent = 'Keep counting visits and mark yours for the “Hide my traffic” filter in Growth.';
    }
  }

  box.addEventListener('change', () => {
    const requested = box.checked;
    try {
      if (requested) localStorage.setItem(key, '1');
      else localStorage.removeItem(key);
    } catch {
      // Read back the actual setting before showing a confirmation.
    }
    refresh(requested);
  }, { signal });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) refresh();
  }, { signal });
  refresh();
}
