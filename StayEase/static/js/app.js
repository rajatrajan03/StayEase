(function () {
  var calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Keep the signup choice in the tab links, including changes before submission.
  var roles = document.querySelector('.pickrole');
  if (roles) {
    function syncRoleLinks() {
      var selected = roles.querySelector('input[name="role"]:checked');
      if (!selected) return;
      document.querySelectorAll('.seg.s a').forEach(function (link) {
        var url = new URL(link.href);
        if (selected.value === 'owner') url.searchParams.set('role', 'owner');
        else url.searchParams.delete('role');
        link.href = url.href;
      });
    }
    roles.addEventListener('change', syncRoleLinks);
    window.addEventListener('pageshow', syncRoleLinks);
  }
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

// dropdowns in our own style; the real <select> stays in the page for forms and validation
(function () {
  var open = null;
  function close() { if (!open) return; open.menu.remove(); open.btn.classList.remove('on'); open = null; }
  function show(sel, btn) {
    close();
    var menu = document.createElement('div');
    menu.className = 'selmenu';
    menu.setAttribute('role', 'listbox');
    [].forEach.call(sel.options, function (o, i) {
      var it = document.createElement('button');
      it.type = 'button';
      it.setAttribute('role', 'option');
      it.className = i === sel.selectedIndex ? 'cur' : '';
      it.textContent = o.value === '' && /^-+$/.test(o.text) ? 'Select' : o.text;
      it.disabled = o.disabled;
      it.addEventListener('click', function () {
        sel.selectedIndex = i;
        sel.dispatchEvent(new Event('input', { bubbles: true }));
        sel.dispatchEvent(new Event('change', { bubbles: true }));
        close(); btn.focus();
      });
      menu.appendChild(it);
    });
    document.body.appendChild(menu);
    var r = btn.getBoundingClientRect(), h = menu.offsetHeight;
    var below = innerHeight - r.bottom > h + 12 || r.top < h + 12;
    menu.style.width = Math.max(r.width, 180) + 'px';
    menu.style.left = Math.min(r.left, innerWidth - menu.offsetWidth - 8) + 'px';
    menu.style.top = (below ? r.bottom + 6 : r.top - h - 6) + 'px';
    btn.classList.add('on');
    open = { menu: menu, btn: btn };
    var cur = menu.querySelector('.cur') || menu.firstChild;
    if (cur) cur.focus({ preventScroll: true });
  }
  document.querySelectorAll('select:not([multiple])').forEach(function (sel) {
    var wrap = document.createElement('span');
    wrap.className = 'sel';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'selbtn';
    btn.setAttribute('aria-haspopup', 'listbox');
    var txt = document.createElement('span');
    btn.appendChild(txt);
    btn.insertAdjacentHTML('beforeend', '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>');
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(btn);
    wrap.appendChild(sel);
    sel.tabIndex = -1;
    function sync() {
      var o = sel.options[sel.selectedIndex], t = o ? o.text : '';
      txt.textContent = /^-+$/.test(t) || !t ? 'Select' : t;
    }
    sel.addEventListener('change', sync);
    sync();
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      if (open && open.btn === btn) close(); else show(sel, btn);
    });
  });
  document.addEventListener('pointerdown', function (e) {
    if (open && !open.menu.contains(e.target) && !open.btn.contains(e.target)) close();
  });
  document.addEventListener('keydown', function (e) {
    if (!open) return;
    if (e.key === 'Escape') { var b = open.btn; close(); b.focus(); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      var items = [].slice.call(open.menu.children), i = items.indexOf(document.activeElement);
      items[(i + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length].focus();
    }
  });
  window.addEventListener('resize', close);
  window.addEventListener('scroll', function (e) { if (open && !open.menu.contains(e.target)) close(); }, true);
})();

// confirmation popups in our own style instead of the browser's
(function () {
  document.querySelectorAll('form[onsubmit*="confirm("]').forEach(function (f) {
    var m = f.getAttribute('onsubmit').match(/confirm\('([^']+)'\)/);
    if (!m) return;
    f.removeAttribute('onsubmit');
    f.addEventListener('submit', function (e) {
      if (f._ok) return;
      e.preventDefault();
      var d = document.createElement('dialog');
      d.className = 'ask';
      var h = document.createElement('h3'); h.textContent = 'Are you sure?';
      var p = document.createElement('p'); p.textContent = m[1];
      var row = document.createElement('div'); row.className = 'acts';
      var no = document.createElement('button'); no.type = 'button'; no.className = 'btn ghost'; no.textContent = 'Keep it';
      var yes = document.createElement('button'); yes.type = 'button'; yes.className = 'btn'; yes.textContent = 'Yes, continue';
      no.onclick = function () { d.close(); };
      yes.onclick = function () { f._ok = true; d.close(); f.requestSubmit(); };
      d.addEventListener('close', function () { d.remove(); });
      row.appendChild(no); row.appendChild(yes);
      d.appendChild(h); d.appendChild(p); d.appendChild(row);
      document.body.appendChild(d);
      d.showModal();
    });
  });
})();
