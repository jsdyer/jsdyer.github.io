(() => {
  function update() {
    const now = new Date();
    const year = now.getFullYear(), month = now.getMonth(), day = now.getDate();
    const season = month === 10 || (month === 11 && day <= 25);
    const strip = document.querySelector('.cc-yule');
    if (strip) strip.hidden = !season;
    // Work in local calendar days, even across daylight-saving transitions.
    const target = month === 11 && day > 25 ? year + 1 : year;
    const left = (Date.UTC(target,11,25) - Date.UTC(year,month,day)) / 86400000;
    for (const clock of document.querySelectorAll('[data-christmas-clock]')) {
      clock.textContent = left === 0 ? 'Merry Christmas!' : left === 1 ? 'Christmas is tomorrow' :
        left + ' days until Christmas';
    }
    for (const dates of document.querySelectorAll('[data-mail-year]')) {
      dates.hidden = Number(dates.dataset.mailYear) !== target;
    }
  }
  update();
  window.addEventListener('pageshow', update);
  setInterval(update, 30000);
  document.addEventListener('visibilitychange', update);
})();
