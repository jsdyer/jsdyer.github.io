(() => {
  const $ = id => document.getElementById(id);
  const frame = document.querySelector('iframe');
  const first = $('first');
  const base = 'https://coolcode.ca/';
  function update() {
    const id = first.value;
    const name = first.selectedOptions[0].textContent;
    const anchor = document.createElement('a');
    anchor.href = base + 'lightkeeper/records/' + id + '/';
    anchor.textContent = name + ' in Lightkeeper';
    const embed = frame.cloneNode(false);
    embed.src = base + 'v2/garden/light/#' + id;
    embed.loading = 'lazy';
    embed.style.cssText = 'border:0;max-width:100%';
    $('code').value = ($('format').value === 'frame' ? embed.outerHTML + '\n<br>\n' : '') + anchor.outerHTML;
    $('status').textContent = '';
  }
  function connect() {
    const picker = frame.contentDocument?.getElementById('station');
    if (!picker || first.options.length) return;
    for (const item of picker.options) first.add(new Option(item.textContent, item.value));
    first.value = picker.value;
    first.addEventListener('change', () => {
      picker.value = first.value;
      picker.dispatchEvent(new Event('change'));
      update();
    });
    picker.addEventListener('change', () => { first.value = picker.value; update(); });
    $('format').addEventListener('change', update);
    $('settings').hidden = false;
    update();
  }
  frame.addEventListener('load', connect);
  connect();
  $('copy').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText($('code').value);
      $('status').textContent = 'Copied.';
    } catch {
      $('code').focus();
      $('code').select();
      $('status').textContent = 'HTML selected. Use your device’s Copy command.';
    }
  });
})();
