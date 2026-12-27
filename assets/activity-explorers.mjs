// These three pages share the metrics bridge. The bridge admits trusted actions
// only. Capture runs before the tool's own handlers, so verify outcomes on the
// next task in the tool's window. No state follows a reader to another page.
function after(doc, read) {
  doc.defaultView?.setTimeout(() => {
    if (!doc.hidden && doc.defaultView) read();
  }, 0);
}

const publicBursts = new Map([
  ['2026-12-24-datadrawer-1', 'drawer-dec24'],
  ['2026-12-24-planetpapers-1', 'planets-dec24'],
  ['2026-12-22-cancon-atlas-1', 'cancon-dec22'],
  ['2026-12-22-businessbench-1', 'business-dec22'],
  ['2026-12-22-planetpapers-1', 'planets-dec22']
]);
const replays = new WeakMap();

function replay(doc, button, track) {
  // Local CSV analysis and the simulated archive have no public case IDs.
  if (!doc.getElementById('reset')?.hidden || !button.textContent.includes('Replay')) return;
  const selected = doc.querySelector('#cases button.case[aria-pressed="true"]');
  const scrub = doc.getElementById('scrub');
  if (!selected || !scrub) return;
  const burst = publicBursts.get(selected.dataset.case) || 'other';
  after(doc, () => {
    if (!button.textContent.includes('Pause') || scrub.value !== scrub.min) return;
    track('replay', burst);
    // The app switches Pause to Replay both on interruption and at the end.
    // Require the natural last frame. Manual scrubbing cancels the observer.
    const view = doc.defaultView;
    const observer = new view.MutationObserver(() => {
      cancel();
      if (!doc.hidden && button.isConnected && scrub.value === scrub.max &&
          button.textContent.includes('Replay')) track('replay-finished');
    });
    const timeout = view.setTimeout(cancel, 15000);
    function cancel() {
      observer.disconnect();
      view.clearTimeout(timeout);
      replays.delete(doc);
    }
    replays.set(doc, cancel);
    observer.observe(button, {childList:true, characterData:true, subtree:true});
  });
}

function robot(doc, type, control, track, features) {
  const id = control.id;
  if (type === 'change' && doc.getElementById('reset')?.hidden) {
    if (['search','filter','sort'].includes(id)) track('filters');
    if (['guide-query','guide-filter','crawl-search','bot-name','bot-day','request-name','request-day'].includes(id))
      track('crawler-filters');
  }
  if (id === 'scrub' || (type === 'click' &&
      (id === 'play' || id === 'peak' || control.matches('#plot button')))) {
    replays.get(doc)?.();
  }
  if ((type === 'change' && id === 'compare') || (type === 'click' && id === 'compare-clue')) {
    if (doc.getElementById('reset')?.hidden) after(doc, () => {
      const result = doc.getElementById('difference');
      if (result && !result.hidden && result.querySelector('table')) track('compare');
    });
    return;
  }
  if (type === 'change' && ['experiment-day','experiment-family'].includes(id)) track('experiments');
  if (type !== 'click') return;
  if (id === 'play') replay(doc, control, track);
  if (control.matches('#cases button.case') && doc.getElementById('reset')?.hidden) track('case');
  if (control.matches('.rp-rules button') && Object.hasOwn(features.pattern.choices, control.value)) {
    track('pattern', control.value);
  }
  if (id === 'crawl-csv' || id === 'request-csv') track('export', id === 'crawl-csv' ? 'daily' : 'requests');
  if (control.matches('#choices button') && control.getAttribute('aria-disabled') !== 'true') {
    after(doc, () => {
      const next = doc.getElementById('next-quiz');
      if (!next || next.hidden || control.getAttribute('aria-disabled') !== 'true') return;
      track('quiz');
      if (next.textContent.trim() === 'Play again') track('quiz-finished');
    });
  }
}

const periods = new Map([
  ['1w','week'], ['1m','month'], ['3m','quarter'], ['1y','year'], ['2y','two-years'],
  ['3y','three-years'], ['5y','five-years'], ['all','all'],
  ['all_retail','retail'], ['all_wholesale','wholesale']
]);
const measures = new Map([
  ['sale_count','sales'], ['price_sum','total'], ['price_avg','average'], ['price_max','highest']
]);

function almanac(doc, type, control, track, features) {
  const id = control.id;
  if (type === 'change') {
    // The word chart redraws on selection. Only the type of action is recorded.
    if (id === 'pair') track('example');
    if (id === 'place') track('keyword');
    if (id === 'trim' && control.checked) track('outlier');
    if (id === 'period' && periods.has(control.value)) track('period', periods.get(control.value));
    if (['tld','compare-input','also'].includes(id)) track('comparison');
  }
  if (type === 'click') {
    if (id === 'reverse-position') track('keyword');
    if (control.matches('#metrics button') && measures.has(control.value)) track('measure', measures.get(control.value));
    if (control.matches('#examples button')) track('example');
    if (control.matches('#impacts summary') && !control.parentElement.open) track('outlier');
    if (id === 'export') track('export');
  }
  if (type !== 'submit') return;
  if (id === 'keyword-form' || id === 'word-form') track('keyword');
  if (id !== 'controls') return;
  track('comparison');
  // Only public extension links in successfully rendered rows are eligible.
  // Never read the text fields, retail keywords, query string or link URLs.
  // A preset left in place must not inflate a particular extension's count.
  const rows = () => Array.from(doc.querySelectorAll('#results th a'));
  const prior = rows();
  const labels = new Map(Object.entries(features.extension.choices).map(([key,label]) => [label,key]));
  after(doc, () => {
    const feedback = doc.getElementById('feedback');
    if (!feedback || feedback.textContent || doc.getElementById('board')?.hidden !== false) return;
    const current = rows();
    if (!current.length || current[0] === prior[0]) return;
    track('comparison-ready');
    const previous = new Set(prior.map(a => a.textContent));
    for (const link of current) {
      if (!previous.has(link.textContent)) track('extension', labels.get(link.textContent) || 'other');
    }
  });
}

const rates = new Map([
  ['14.4','kb14'], ['28.8','kb28'], ['33.6','kb33'], ['53.2','kb53'],
  ['56','kb56'], ['128','kb128'], ['1500','kb1500']
]);

function shareware(doc, type, control, track) {
  const id = control.id;
  function modem(rate) {
    if (rates.has(rate)) track('modem', rates.get(rate));
  }
  if (type === 'change') {
    if (['q','inside','year','subject','sized','parent','edition'].includes(id)) track('filters');
    if (['eff','variant','bytes'].includes(id)) track('estimate');
    if (['speed','batchSpeed','budgetSpeed','allSpeed'].includes(id)) modem(control.value);
    if (['minutes','budgetSpeed','budgetEff'].includes(id)) track('budget');
    if (['allSpeed','allEff'].includes(id)) track('marathon');
    if (id === 'disks') track('floppy');
  }
  if (type !== 'click') return;
  if (control.matches('#rates button')) after(doc, () => modem(doc.getElementById('speed')?.value));
  if (id === 'goAll' || id === 'v90') track('marathon');
  if (id === 'v90') modem('53.2');
  if (id === 'csv') track('export');
  if (id === 'random') track('item', 'random');
  if (control.matches('#shelf button[data-id]')) track('item', 'browse');
  if (id === 'goDisk') track('floppy');
  if (id === 'smallDisk') track('floppy', 'fits');
  if (id === 'bigDisk') track('floppy', 'over');
  if (id === 'switchDisk') track('floppy', 'packages');
  if (control.matches('#edges button')) track('floppy', 'edge');
  if (id === 'goBudget' || control.matches('#bands button')) track('budget');
  if (id === 'fits' || id === 'long') {
    track('budget');
    const mode = id === 'fits' ? 'fit' : 'long';
    after(doc, () => {
      if (doc.getElementById('sized')?.value === mode && doc.getElementById('shelf')?.childElementCount) {
        track('budget-results', mode);
      }
    });
  }
  if (['enqueue','preset','buddies'].includes(id)) {
    const queue = doc.getElementById('queue');
    if (!queue) return;
    const before = queue.childElementCount;
    after(doc, () => {
      if (id === 'enqueue') {
        if (queue.childElementCount > before) track('queue-add');
      } else if (queue.childElementCount) track('queue-preset', id === 'preset' ? 'pc' : 'im');
    });
  }
}

export function explorers(tool, event, track, features) {
  const {type, target} = event;
  const doc = target.ownerDocument;
  const control = type === 'click' ? target.closest?.('button, a, summary') : target;
  if (!control || control.disabled || !doc) return;
  if (tool === 'robotwatch' && doc.getElementById('archive-ready')) robot(doc, type, control, track, features);
  if (tool === 'domainalmanac' && doc.getElementById('controls')) almanac(doc, type, control, track, features);
  if (tool === 'sharewareshelf' && doc.getElementById('shelf')) shareware(doc, type, control, track);
}
