import { getMetrics } from './stats.mjs';
import { openSection } from './overview.mjs';

// A tab can stay open across releases. Offer a fresh document without
// discarding a visitor report, imported CSV or an unsaved lineup.
async function checkEdition() {
  const edition=document.querySelector('meta[name="admin-build"]')?.content;
  if (!edition || edition==='local') return;
  try {
    const response=await fetch('./version.json?check='+Date.now(),{
      cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(8000)
    });
    if (!response.ok) return;
    const {version}=await response.json();
    if (!/^[a-f0-9]{16}$/.test(version) || version===edition) return;
    const next=new URL(location.href);
    next.search='?v='+version;
    document.getElementById('new-build-link').href=next.href;
    document.getElementById('new-build').hidden=false;
  } catch { /* An unavailable edition hint must not block sign-in. */ }
}
checkEdition();
window.addEventListener('pageshow', event=>{if(event.persisted)checkEdition();});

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

window.addEventListener('pagehide', () => lock());
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (current || !tokenInput.value.trim()) return;
  const controller = new AbortController();
  const session = {
    token: tokenInput.value.trim(), signal: controller.signal, controller,
    lock() {
      if (current === session) {
        lock('Please sign in again.');
        tokenInput.focus();
      }
    },
  };
  current = session;
  tokenInput.value = '';
  unlock.disabled = true;
  status.textContent = 'Checking owner access…';
  try {
    // The collector checks the GitHub identity before returning any statistics.
    const metrics = await getMetrics(session, 7);
    const { openDashboard } = await import('./admin.mjs');
    if (current !== session) return;
    dashboard.replaceChildren(document.getElementById('dashboard-layout').content.cloneNode(true));
    await openDashboard(session, metrics);
    if (current !== session) return;
    const signOut = document.getElementById('sign-out');
    signOut.addEventListener('click', () => { lock(); tokenInput.focus(); });
    gate.hidden = true;
    dashboard.hidden = false;
    document.getElementById('refresh-overview').addEventListener('click',checkEdition);
    if (!openSection(location.hash)) document.getElementById('overview').focus({preventScroll:true});
  } catch (error) {
    if (current !== session) return;
    lock(error.message || 'Sign-in failed. Try again.');
    tokenInput.focus();
  }
});
unlock.disabled = false;
