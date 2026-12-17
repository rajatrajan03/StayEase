(function () {
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // password show / hide
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-eye]');
    if (!b) return;
    var i = b.parentNode.querySelector('input');
    i.type = i.type === 'password' ? 'text' : 'password';
    b.classList.toggle('on');
  });
  // password strength
  var pw = document.querySelector('[data-strength]');
  if (pw) pw.addEventListener('input', function () {
    var v = pw.value, n = (v.length >= 8) + /[A-Z]/.test(v) + /\d/.test(v) + /[^A-Za-z0-9]/.test(v);
    document.querySelector('.meter').dataset.n = v ? Math.max(n, 1) : 0;
  });
  if (calm) return;
  // count up plain numbers in stat cards
  document.querySelectorAll('.stat b').forEach(function (el) {
    var m = el.textContent.trim().match(/^(\u20b9?)(\d+)(%?)$/);
    if (!m || +m[2] === 0) return;
    var end = +m[2], t0 = null;
    function f(t) {
      t0 = t0 || t;
      var k = Math.min((t - t0) / 900, 1);
      el.textContent = m[1] + Math.round(end * (1 - Math.pow(1 - k, 3))).toLocaleString('en-IN') + m[3];
      if (k < 1) requestAnimationFrame(f);
    }
    requestAnimationFrame(f);
  });
  // soft light that follows the pointer across cards
  if (matchMedia('(hover: hover)').matches) {
    document.addEventListener('pointermove', function (e) {
      var c = e.target.closest('.pc, .stat');
      if (!c) return;
      var r = c.getBoundingClientRect();
      c.style.setProperty('--mx', (e.clientX - r.left) + 'px');
      c.style.setProperty('--my', (e.clientY - r.top) + 'px');
    }, { passive: true });
  }
})();
