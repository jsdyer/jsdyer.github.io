import {
  forget,
  remember,
  preferenceKey,
  savedPreference,
  setPreference,
} from './session.mjs';
import { getMetrics, privateRequest } from './stats.mjs';
import { openSection } from './overview.mjs';
import { initializeBrowserExclusion } from './browser-exclusion.mjs';

// A tab can stay open across releases. Offer a fresh document without
// discarding a visitor report, imported CSV or an unsaved lineup.
async function checkEdition() {
  const edition = document.querySelector('meta[name="admin-build"]')?.content;
  if (!edition || edition === 'local') return;
  try {
    const response = await fetch('./version.json?check=' + Date.now(), {
      cache: 'no-store',
      credentials: 'omit',
      redirect: 'error',
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) return;
    const { version } = await response.json();
    if (!/^[a-f0-9]{16}$/.test(version) || version === edition) return;
    const next = new URL(location.href);
    next.search = '?v=' + version;
    document.getElementById('new-build-link').href = next.href;
    document.getElementById('new-build').hidden = false;
  } catch {
    /* An unavailable edition hint must not block sign-in. */
  }
}
checkEdition();
window.addEventListener('pageshow', (event) => {
  if (event.persisted) checkEdition();
});

const gate = document.getElementById('gate');
const form = document.getElementById('sign-in');
const tokenInput = document.getElementById('owner-token');
const unlock = document.getElementById('unlock');
const status = document.getElementById('sign-in-status');
const dashboard = document.getElementById('dashboard');
let current;

function lock(message = 'Admin locked.') {
  if (current) {
    current.token = '';
    current.controller.abort();
    current = undefined;
  }
  dashboard.hidden = true;
  dashboard.replaceChildren();
  gate.hidden = false;
  tokenInput.value = '';
  unlock.disabled = false;
  status.textContent = message;
}

const keep = document.getElementById('remember-owner');
const retry = document.getElementById('forget-owner');
let ending = false;
async function signOut(message = 'Admin locked.') {
  if (ending) return;
  const persisted = current?.saved || !!savedPreference();
  lock(message);
  tokenInput.focus();
  if (!persisted) return;
  ending = true;
  unlock.disabled = true;
  retry.hidden = true;
  try {
    try {
      setPreference('ending');
    } catch {}
    await forget();
    try {
      setPreference(null);
    } catch {}
    keep.checked = false;
    status.textContent = message;
  } catch {
    retry.hidden = false;
    retry.textContent = 'Finish signing out';
    status.textContent =
      'Locked here. The server could not confirm sign-out. Reconnect and finish signing out, or revoke the GitHub token.';
  } finally {
    ending = false;
    unlock.disabled = !retry.hidden;
  }
}
retry.onclick = () => signOut();
window.addEventListener('pagehide', () => lock());
window.addEventListener('pageshow', (event) => {
  if (event.persisted) restore();
});
window.addEventListener('storage', (event) => {
  if (
    current?.saved &&
    (event.key === preferenceKey() || event.key === null) &&
    savedPreference() !== 'yes'
  )
    lock('Signed out in another tab.');
});
// A direct VPS bookmark must work during a reporting outage. Only
// mount the owner panel after the Worker has independently checked access.
function excludeOwnerFromAI() {
  // A local opt-out, never a credential. Retain after sign-out on this browser.
  try { localStorage.setItem('coolcode:exclude-ai', '1'); } catch {}
}
async function showVps(session) {
  const initial = await privateRequest('/admin/vps', session);
  excludeOwnerFromAI();
  const {initializeVps} = await import('./vps.mjs');
  if (current !== session) return;
  const panel = document.getElementById('dashboard-layout').content.querySelector('#vps').cloneNode(true);
  const bar = document.createElement('div');
  bar.className = 'vp-links';
  const notice = document.createElement('span');
  notice.setAttribute('role','status');
  const lockButton = document.createElement('button');
  lockButton.textContent = 'Lock admin';
  lockButton.onclick = () => signOut();
  for (const [text,hash] of [['All reports','#overview'],['Cloudflare usage','#cloudflare']]) {
    const link = document.createElement('a');
    link.href = hash;
    link.textContent = text;
    bar.append(link);
  }
  bar.append(notice, lockButton);
  dashboard.replaceChildren(bar,panel);
  panel.querySelector('details').open = true;
  initializeVps(session, privateRequest, initial);
  gate.hidden = true;
  dashboard.hidden = false;
  let busy = false;
  const change = async () => {
    if (location.hash === '#vps' || busy || !panel.isConnected) return;
    busy = true;
    notice.textContent = 'Opening reports…';
    try {
      await showReports(session);
      window.removeEventListener('hashchange',change);
    } catch (e) {
      if (session.signal.aborted) return;
      if (e.status === 401 || e.status === 403) return session.lock();
      if (!panel.isConnected) return lock('Reopen admin to try again.');
      history.replaceState(null, '', '#vps');
      notice.textContent = 'Other reports are unavailable. Try again later.';
    } finally { busy = false; }
  };
  window.addEventListener('hashchange',change,{signal:session.signal});
  if(location.hash !== '#vps') void change();
}

async function showReports(session) {
    // The collector checks the GitHub identity before returning any statistics.
    const metrics = await getMetrics(session, 7);
    excludeOwnerFromAI();
    const { openDashboard } = await import('./admin.mjs');
    if (current !== session) return;
    dashboard.replaceChildren(
      document.getElementById('dashboard-layout').content.cloneNode(true),
    );
    await openDashboard(session, metrics);
    if (current !== session) return;
    initializeBrowserExclusion(session.signal);
    const lockButton = document.getElementById('sign-out');
    document.getElementById('session-kind').textContent = session.saved
      ? 'Saved on this browser for up to 30 days'
      : 'This tab only';
    lockButton.addEventListener('click', () => signOut());
    gate.hidden = true;
    dashboard.hidden = false;
    document
      .getElementById('refresh-overview')
      .addEventListener('click', checkEdition);
    if (!openSection(location.hash))
      document.getElementById('overview').focus({ preventScroll: true });
}

async function start(restoring = false) {
  if (current || ending || (!restoring && !tokenInput.value.trim())) return;
  const controller = new AbortController();
  const session = {
    token: restoring ? '' : tokenInput.value.trim(),
    saved: restoring || keep.checked,
    signal: controller.signal,
    controller,
    lock() {
      if (current === session) void signOut('Please sign in again.');
    },
  };
  current = session;
  tokenInput.value = '';
  unlock.disabled = true;
  status.textContent = 'Checking owner access…';
  try {
    if (session.saved && !restoring) {
      try {
        setPreference('yes');
      } catch {
        throw Error(
          'This browser blocks saved sessions. Leave the box unchecked to sign in for this tab.',
        );
      }
      await remember(
        session.token,
        AbortSignal.any([session.signal, AbortSignal.timeout(15000)]),
      );
      session.token = '';
    }
    if (location.hash === '#vps') await showVps(session);
    else await showReports(session);
  } catch (error) {
    if (current !== session) return;
    if (session.saved && [401, 403].includes(error.status)) {
      await signOut(
        error.signIn
          ? error.message
          : restoring
            ? 'Saved session expired. Please sign in again.'
            : 'This browser did not restore the session. Allow partitioned cookies or leave the box unchecked.',
      );
      return;
    }
    lock(error.message || 'Sign-in failed. Try again.');
    if (savedPreference() === 'yes') {
      retry.hidden = false;
      retry.textContent = 'Forget saved session';
    }
    tokenInput.focus();
  }
}
function restore() {
  const state = savedPreference();
  if (state === 'ending') {
    void signOut();
    return;
  }
  if (state === 'yes') {
    keep.checked = true;
    void start(true);
  }
}
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!retry.hidden) {
    const token = tokenInput.value,
      checked = keep.checked;
    await signOut();
    if (!retry.hidden) return;
    tokenInput.value = token;
    keep.checked = checked;
  }
  await start();
});
unlock.disabled = false;
restore();
