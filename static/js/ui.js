// Auto-dismiss alerts after 5s (pause on hover)
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.alert[data-autodismiss="true"]').forEach(el => {
    let timer = setTimeout(() => el.classList.add('d-none'), 5000);
    el.addEventListener('mouseenter', () => clearTimeout(timer));
  });

  // Mark active nav link
  const path = location.pathname.toLowerCase();
  document.querySelectorAll('.navbar .nav-link').forEach(a=>{
    if(path.startsWith(a.getAttribute('href').toLowerCase())){
      a.classList.add('active');
    }
  });

  // Focus first invalid field if present
  const firstInvalid = document.querySelector('.is-invalid, .was-validated .form-control:invalid');
  if(firstInvalid) firstInvalid.focus();
});
