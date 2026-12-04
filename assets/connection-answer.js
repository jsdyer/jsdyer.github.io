// Keep the headline tied to the active selection, including empty and loading states.
window.showComparison = (headline, detail = '') => {
  const box = document.getElementById('comparison-answer');
  const strong = document.createElement('strong');
  strong.textContent = headline;
  box.replaceChildren(strong);
  if (detail) {
    const line = document.createElement('p');
    line.textContent = detail;
    box.append(line);
  }
  box.hidden = !headline;
};
