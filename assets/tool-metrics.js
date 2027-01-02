// The build supplies public sections and eligible tool IDs. Never send a page URL.
(function () {
  if (location.origin !== 'https://coolcode.ca' || window.top !== window) return;
  const home = ['/', '/index.html', '/v1/', '/v1/index.html'].includes(location.pathname);
  const routes = /*COUNT_ROUTES*/null;
  if (!routes || window.coolcodeCounterStarted) return;
  const [, parent, child] = location.pathname.split('/');
  const section = routes.merged?.[child] === parent ? child : parent;
  const registered = routes.tools.includes(section) || Object.hasOwn(routes.merged || {}, section);

  // Only buffer sanitized coordinates during parsing. Recheck the completed
  // page before sending anything, and keep the pageview first in the queue.
  const early = [];
  let deliver = problem => early.push(problem);
  let monitoring = false;
  start();

  function excluded() {
    return navigator.globalPrivacyControl === true || navigator.doNotTrack === '1' || window.doNotTrack === '1' ||
      document.querySelector('html[data-coolcode-redirect], meta[name="robots" i][content*="noindex" i], meta[http-equiv="refresh" i]');
  }
  function diagnosticsAllowed() {
    try {
      return window.sessionStorage.getItem('coolcode:vps-diagnostics-consent') === 'enabled' && !excluded();
    } catch { return false; }
  }

  function start() {
    if (window.coolcodeCounterStarted) return;
    if (!monitoring && !document.prerendering && (home || registered) &&
        parent !== 'admin' && parent !== 'report' && diagnosticsAllowed()) {
      monitoring = true;
      monitorPublicErrors();
    }
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', start, {once:true});
      return;
    }
    // A browser can prepare a page speculatively and never open it.
    // Wait for activation, then run the ordinary opt-out and one-load checks.
    if (document.prerendering) {
      document.addEventListener('prerenderingchange', start, {once:true});
      return;
    }
    // Only the build can supply a page label. Never derive one from the visitor address.
    const page = document.querySelector('meta[name="coolcode-page"]')?.content;
    const named = typeof page === 'string' && /^[a-f0-9]{16}$/.test(page);
    const hub = home || routes.sections.includes(section) || named;
    if (!hub && !registered) return;
    // Resolve one pre-registered ID on load. Tab changes and embedded views
    // never generate another pageview. No URL, query or fragment is sent.
    const paths = routes.extra?.[parent];
    const relative = location.pathname.slice(parent.length + 2);
    const extra = !hub && parent === section && Array.isArray(paths)
      ? paths.find(([prefix]) => relative.startsWith(prefix) || relative + '/' === prefix)
      : null;
    const tool = hub ? 'site' : extra ? extra[1] : section;
    if (window.coolcodeCounterStarted || excluded()) return;
    window.coolcodeCounterStarted = true;

    const frame = document.createElement('iframe');
    frame.hidden = true;
    frame.title = 'Anonymous site counter';
    frame.referrerPolicy = 'no-referrer';
    let queue = [];
    function send(event) {
      if (event.type === 'browser-error' && !diagnosticsAllowed()) return;
      try {
        if (typeof frame.contentWindow?.countToolEvent === 'function') {
          frame.contentWindow.countToolEvent(event);
        } else if (queue.length < 12) queue.push(event);
      } catch {
        // Browser privacy controls can prevent measurement.
      }
    }
    frame.addEventListener('load', () => {
      const pending = queue;
      queue = [];
      for (const event of pending) send(event);
    });
    frame.src = '/metrics/bridge.html?v=direct-5';
    document.body.appendChild(frame);
    send(named ? {type:'pageview',tool,page} : {type:'pageview',tool});
    deliver = problem => send({type:'browser-error', tool, ...problem});
    for (const problem of early) deliver(problem);
    early.length = 0;
    if (tool !== 'site') window.coolcodeSuggestionEvent = event => {
      if (event?.type === 'suggestion' && event.tool === section && event.target !== tool && event.target !== section &&
          (routes.tools.includes(event.target) || Object.hasOwn(routes.merged || {}, event.target)) &&
          ['show','follow'].includes(event.kind))
        send({type:'suggestion', tool, target:event.target, kind:event.kind});
    };
    /*SITE_ONLY_START*/
    // This surface shares one page ID across all three activities.
    if (page === '9be80506c7b5b08a') {
      window.coolcodeOldWebChoice = choice => send({
        type:'old-web', tool:'site', experience:choice.experience,
        open:choice.open, year:choice.year, city:choice.city
      });
    }
    if (!home) return;

    function measureFeatured(grid) {
      if (grid.dataset.metricsBound) return;
      grid.dataset.metricsBound = 'true';
      const {experiment, variant} = grid.dataset;
      const viewed = new Set(), clicked = new Set();
      const record = (type, tool) => send({type, tool, experiment, variant});
      function impression(tool) {
        if (!viewed.has(tool)) { viewed.add(tool); record('impression', tool); }
      }
      const cards = grid.querySelectorAll('[data-featured-card]');
      if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver(entries => {
          for (const entry of entries) if (entry.isIntersecting) {
            impression(entry.target.dataset.featuredCard); observer.unobserve(entry.target);
          }
        });
        for (const card of cards) observer.observe(card);
      } else for (const card of cards) impression(card.dataset.featuredCard);
      function activate(e) {
        if (e.type === 'auxclick' && e.button !== 1) return;
        const link = e.target.closest?.('a[data-featured-tool]');
        if (!link || !grid.contains(link)) return;
        const tool = link.dataset.featuredTool;
        impression(tool);
        if (!clicked.has(tool)) { clicked.add(tool); record('click', tool); }
      }
      grid.addEventListener('click',activate);
      grid.addEventListener('auxclick',activate);
    }
    const grid = document.querySelector('[data-featured-grid]');
    if (!grid) return;
    if (grid.dataset.featuredReady === 'true') measureFeatured(grid);
    else grid.addEventListener('coolcode:featured-ready', () => measureFeatured(grid), {once:true});

    /*SITE_ONLY_END*/
  }

  // The bridge receives only fixed labels and coordinates. Never forward
  // exception messages, filenames from users, URLs or raw stack traces.
  function monitorPublicErrors() {
    const sources = new Set(['app.js','app.mjs','main.js','main.mjs','model.js','model.mjs','index.js','index.mjs',
      'script.js','script.mjs','ui.js','ui.mjs','common.js','common.mjs','tool-metrics.js','tool-index.js','featured.js']);
    const kinds = new Set(['TypeError','ReferenceError','RangeError','SyntaxError','URIError','EvalError','AggregateError']);
    const sent = new Set();
    const path = location.pathname;

    function sourceFile(url) {
      if (typeof url !== 'string' || !url.startsWith('https://')) return;
      const file = new URL(url);
      if (file.origin !== location.origin || file.username || file.password) return;
      if (file.pathname === path) return 'inline';
      if (!file.pathname.startsWith('/assets/') && !(parent && file.pathname.startsWith('/' + parent + '/'))) return;
      if (!/\.m?js$/i.test(file.pathname)) return;
      const name = file.pathname.split('/').pop();
      return sources.has(name) ? name : 'other-module';
    }
    function report(url, line, col, error, via) {
      if (!Number.isSafeInteger(line) || line < 1 || line > 1000000) return;
      const source = sourceFile(url);
      if (!source) return;
      const name = error?.name;
      const kind = kinds.has(name) ? name : 'Error';
      const column = Number.isSafeInteger(col) && col > 0 && col <= 1000000 ? col : 0;
      const key = [source, line, column, kind].join('|');
      if (sent.has(key)) return;
      sent.add(key);
      deliver({kind, source, line, column, via});
    }

    window.addEventListener('error', event => {
      if (sent.size >= 3 || !diagnosticsAllowed()) return;
      try {
        report(event.filename, event.lineno, event.colno, event.error, 'error');
      } catch { /* Malformed sources and custom error objects are optional. */ }
    });
    window.addEventListener('unhandledrejection', event => {
      if (sent.size >= 3 || !diagnosticsAllowed()) return;
      try {
        const reason = event.reason;
        const stack = reason instanceof Error && reason.stack;
        if (typeof stack !== 'string') return;
        // Inspect the first script frame locally. Never attribute a failure
        // in an external script to the first CoolCode call further down.
        for (const row of stack.slice(0, 16384).split('\n')) {
          const frame = /(?:^\s*at\s+(?:.+?\s+\()?|^[^@]*@)([^\s()]+):(\d+):(\d+)\)?$/.exec(row);
          if (!frame) continue;
          report(frame[1], Number(frame[2]), Number(frame[3]), reason, 'rejection');
          break;
        }
      } catch { /* An error handler must not cause a second error. */ }
    });
  }
})();
