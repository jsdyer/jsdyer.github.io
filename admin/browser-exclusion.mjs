// Shared with the public counter. Store only an opt-out flag, independent of sign-in.
const key = 'coolcode:exclude-browser';

export function initializeBrowserExclusion(signal) {
  const box = document.getElementById('exclude-browser');
  const status = document.getElementById('exclude-browser-status');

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
    } else if (box.checked) {
      status.textContent = 'Excluded on this profile across networks. Past counts stay unchanged.';
    } else if (navigator.globalPrivacyControl || navigator.doNotTrack === '1' || window.doNotTrack === '1') {
      status.textContent = 'This browser already requests no tracking.';
    } else {
      status.textContent = 'Skip future views and actions. Set this on each browser and device you use.';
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
