// Keep each tool's index on its own page. Business Bench and ATIP read
// fragments, so their search terms stay out of the initial HTTP request.
for (const form of document.querySelectorAll('#quick-lookups form')) {
  const input = form.elements.q;
  input.addEventListener('input', () => input.setCustomValidity(''));
  form.addEventListener('submit', event => {
    const q = input.value.trim();
    if (q.length < Math.max(1, input.minLength)) {
      event.preventDefault();
      input.setCustomValidity(input.minLength === 2 ? 'Enter at least two characters.' : 'Enter a search term.');
      input.reportValidity();
      return;
    }
    input.value = q;
    if (form.hasAttribute('data-fragment')) {
      event.preventDefault();
      const url = new URL(form.action);
      url.hash = new URLSearchParams(new FormData(form)).toString();
      location.assign(url);
    }
  });
  if (form.elements.jurisdiction) form.elements.jurisdiction.hidden = false;
  form.hidden = false;
}
