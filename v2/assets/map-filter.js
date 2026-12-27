(() => {
  const input = document.getElementById('map-query');
  const groups = [...document.querySelectorAll('.cc-map section')];
  function update() {
    const words = input.value.toLowerCase().trim().split(/\s+/);
    let count = 0;
    for (const group of groups) {
      const heading = group.querySelector('h2').textContent;
      let visible = 0;
      for (const li of group.querySelectorAll('li')) {
        const text = (heading+' '+li.textContent).toLowerCase();
        li.hidden = !words.every(word => text.includes(word));
        if (!li.hidden) visible++;
      }
      group.hidden = !visible;
      document.querySelector('.map-jumps a[href="#'+group.id+'"]').hidden = !visible;
      count += visible;
    }
    document.getElementById('map-count').textContent = count
      ? count+' matching '+(count===1?'link':'links')
      : 'No matching links. Try fewer words or clear the filter.';
  }
  document.getElementById('map-label').hidden = false;
  input.addEventListener('input',update);
  window.addEventListener('pageshow',update);
  update();
})();
