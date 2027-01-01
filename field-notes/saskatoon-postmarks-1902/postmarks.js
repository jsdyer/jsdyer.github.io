(() => {
  const choices = document.querySelector('.choices');
  const buttons = choices.querySelectorAll('button');
  const banks = document.getElementById('banks');
  const result = document.getElementById('result');
  const hints = {
    west: 'The west bank office only opened in 1900, five years after the envelope was mailed.',
    split: 'The different names are the trick. The first office changed its name between those dates.',
    east: 'Right! Follow the east column down to see the office change names.',
  };

  for (const button of buttons) {
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => {
      for (const other of buttons) other.setAttribute('aria-pressed', String(button === other));
      banks.hidden = false;
      result.textContent = hints[button.dataset.guess];
    });
  }
  banks.hidden = location.hash !== '#banks';
  choices.hidden = false;
  window.addEventListener('hashchange', () => {
    if (location.hash === '#banks') {
      banks.hidden = false;
      banks.scrollIntoView();
    }
  });
})();
