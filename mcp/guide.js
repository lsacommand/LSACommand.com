const guide = document.querySelector('.guide');
let timer;
guide.querySelectorAll('[data-copy]').forEach(button => {
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      const status = guide.querySelector('[role=status]');
      status.textContent = 'Copied to clipboard';
      clearTimeout(timer);
      timer = setTimeout(() => { status.textContent = ''; }, 1800);
    } catch {
      window.prompt('Select and copy this text', button.dataset.copy);
    }
  });
});
guide.querySelectorAll('.switch').forEach(group => {
  const tabs = group.querySelectorAll('.options button');
  const panels = group.querySelectorAll('.panel');
  function select(index) {
    tabs.forEach((tab, i) => tab.setAttribute('aria-pressed', String(i === index)));
    panels.forEach((panel, i) => panel.hidden = i !== index);
  }
  tabs.forEach((tab, i) => tab.addEventListener('click', () => select(i)));
  group.querySelector('.options').hidden = false;
  group.classList.add('ready');
  select(0);
});
guide.querySelectorAll('.builder').forEach(form => {
  const output = form.querySelector('[data-ask]');
  const fields = [...form.querySelectorAll('input')];
  form.hidden = false;
  function clear() {
    output.hidden = true;
    output.querySelector('span').textContent = '';
    output.querySelector('button').dataset.copy = '';
    fields.forEach(input => input.setCustomValidity(''));
  }
  form.oninput = form.onreset = clear;
  form.onsubmit = event => {
    event.preventDefault();
    let text = '';
    for (const period of form.querySelectorAll('fieldset')) {
      const inputs = [...period.querySelectorAll('input')];
      if (!inputs.some(input => input.value)) {
        inputs[0].setCustomValidity('Add at least one total for this week.');
      } else if (inputs[1].valueAsNumber > inputs[0].valueAsNumber) {
        inputs[1].setCustomValidity('Check the numbers. Bookings exceed leads.');
      }
      if (!form.reportValidity()) return;
      text += period.querySelector('legend').textContent + ' — ' +
        inputs.map(input => input.parentElement.textContent + ' ' + (input.value || 'unknown')).join(', ') + '. ';
    }
    text += output.dataset.ask;
    output.querySelector('span').textContent = text;
    output.querySelector('button').dataset.copy = text;
    output.hidden = false;
  };
});
const links = [...guide.querySelectorAll('aside nav a')];
function highlight() {
  const active = links.filter(a => document.querySelector(a.hash).getBoundingClientRect().top < 125).pop();
  links.forEach(a => a === active ? a.setAttribute('aria-current','location') : a.removeAttribute('aria-current'));
}
window.addEventListener('scroll', highlight, {passive:true});
highlight();
