// Only the selected tool runs. Removing its frame stops audio, clocks and downloads.
(() => {
  const desk = document.getElementById('data-desk');
  let frame, observer;
  function unmount() {
    observer?.disconnect();
    frame?.remove();
    frame = observer = null;
  }
  function show() {
    const slot = desk.querySelector('[role=tabpanel]:not([hidden]) .play-window');
    if (frame && frame.parentElement === slot) return;
    unmount();
    if (!slot) return;
    const view = document.createElement('iframe');
    frame = view;
    view.title = slot.dataset.title;
    view.src = slot.dataset.play;
    view.addEventListener('load', () => {
      if (frame !== view) return;
      const doc = view.contentDocument;
      const play = doc?.getElementById('play');
      if (!play) {
        unmount();
        slot.textContent = 'The preview could not open. Try the full tool below.';
        return;
      }
      const fit = () => {
        if (frame !== view) return;
        const height = Math.ceil(Math.max(doc.body.getBoundingClientRect().bottom,
          play.getBoundingClientRect().bottom) + view.contentWindow.scrollY + 2);
        // Leave room for expanded regional test histories on narrow screens.
        if (height > 40) view.style.height = Math.min(height,8000) + 'px';
      };
      observer = new ResizeObserver(fit);
      observer.observe(doc.body);
      observer.observe(play);
      fit();
    });
    slot.replaceChildren(view);
  }
  const changes = new MutationObserver(show);
  for (const slot of desk.querySelectorAll('.play-window')) {
    changes.observe(slot.parentElement,{attributes:true,attributeFilter:['hidden']});
  }
  show();
})();
