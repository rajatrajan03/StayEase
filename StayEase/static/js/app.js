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

// flash messages in the app behave like toasts
document.querySelectorAll('.wrap > .alert').forEach(function (a, i) {
  a.classList.add('toast');
  a.style.setProperty('--n', i);
  setTimeout(function () { a.classList.add('bye'); setTimeout(function () { a.remove(); }, 450); }, 4800 + i * 500);
  a.addEventListener('click', function () { a.remove(); });
});

// live notifications: checks every 15 seconds while the tab is open and visible
(function () {
  var box = document.getElementById('notif');
  if (!box) return;
  var bell = box.querySelector('.bell'), menu = box.querySelector('.menu'), newest = null;
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function badge(n) {
    var b = bell.querySelector('b');
    if (!n) { if (b) b.remove(); return; }
    if (!b) b = bell.appendChild(el('b'));
    b.textContent = n > 9 ? '9+' : n;
  }
  function toast(item) {
    var t = el('a', 'alert toast live', item.message);
    t.href = item.url;
    t.style.setProperty('--n', document.querySelectorAll('.alert.toast').length);
    document.body.appendChild(t);
    bell.classList.remove('ring-it'); void bell.offsetWidth; bell.classList.add('ring-it');
    setTimeout(function () { t.classList.add('bye'); setTimeout(function () { t.remove(); }, 450); }, 6500);
  }
  function load() {
    if (document.hidden) return;
    fetch('/notifications/feed/', { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok || r.redirected) throw 0; return r.json();
    }).then(function (d) {
      menu.textContent = '';
      if (!d.items.length) menu.appendChild(el('div', 'mut', 'No notifications yet'));
      d.items.forEach(function (n) {
        var a = el('a', 'nt' + (n.read ? '' : ' new'));
        a.href = n.url;
        a.appendChild(el('span', null, n.message));
        a.appendChild(el('small', 'mut', n.when));
        menu.appendChild(a);
      });
      badge(box.open ? 0 : d.unread);
      var top = d.items.length ? d.items[0].id : 0;
      if (newest !== null) d.items.filter(function (n) { return n.id > newest && !n.read; }).slice(0, 3).forEach(toast);
      newest = Math.max(newest || 0, top);
    }).catch(function () {});
  }
  box.addEventListener('toggle', function () {
    if (box.open) { badge(0); fetch('/notifications/read/', { credentials: 'same-origin' }); }
    else load();
  });
  document.addEventListener('click', function (e) { if (box.open && !box.contains(e.target)) box.open = false; });
  document.addEventListener('visibilitychange', load);
  load();
  setInterval(load, 15000);
})();
