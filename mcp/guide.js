document.querySelectorAll('.mcp button[hidden]').forEach(button => {
  const text = button.dataset.url || button.previousElementSibling.textContent;
  const label = button.textContent;
  button.hidden = false;
  button.setAttribute('aria-live', 'polite');
  let timer;
  button.addEventListener('click', async () => {
    clearTimeout(timer);
    try {
      await navigator.clipboard.writeText(text);
      button.textContent = 'Copied!';
      timer = setTimeout(() => { button.textContent = label; }, 2200);
    } catch {
      window.prompt('Select and copy this text', text);
    }
  });
});
