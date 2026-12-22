document.querySelectorAll('input[type="file"]').forEach(input => {
  input.addEventListener('change', () => {
    const name = input.files && input.files[0] ? input.files[0].name : '';
    const hint = input.parentElement.querySelector('.field-hint');
    if (hint && name) hint.textContent = `Selected: ${name}`;
  });
});
