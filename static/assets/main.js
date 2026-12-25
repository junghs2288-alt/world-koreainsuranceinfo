/* World Daily Brief — menu, reading progress, search, back to top */
(function () {
  'use strict';

  var header = document.getElementById('site-header');
  var toggle = document.querySelector('.nav-toggle');
  var nav = document.getElementById('site-nav');

  function closeNav() {
    if (!nav) return;
    nav.classList.remove('open');
    if (toggle) {
      toggle.classList.remove('is-open');
      toggle.setAttribute('aria-expanded', 'false');
      toggle.setAttribute('aria-label', 'Open menu');
    }
    document.body.classList.remove('nav-open');
  }

  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      document.body.classList.toggle('nav-open', open);
    });
    nav.querySelectorAll('a').forEach(function (a) {
      a.addEventListener('click', closeNav);
    });
    document.addEventListener('click', function (e) {
      if (!nav.classList.contains('open')) return;
      if (nav.contains(e.target) || toggle.contains(e.target)) return;
      closeNav();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeNav();
    });
  }

  var bar = document.getElementById('read-progress');
  var body = document.querySelector('.post-body');
  var toTop = document.getElementById('to-top');

  function onScroll() {
    var y = window.scrollY || window.pageYOffset || 0;
    if (header) header.classList.toggle('is-scrolled', y > 8);
    if (toTop) toTop.classList.toggle('show', y > 700);
    if (bar && body) {
      var rect = body.getBoundingClientRect();
      var top = rect.top + y;
      var total = rect.height - window.innerHeight * 0.6;
      var pct = total > 0 ? ((y - top + window.innerHeight * 0.35) / total) * 100 : 100;
      pct = Math.max(0, Math.min(100, pct));
      bar.style.width = pct + '%';
    }
  }

  var ticking = false;
  window.addEventListener('scroll', function () {
    if (ticking) return;
    ticking = true;
    window.requestAnimationFrame(function () {
      ticking = false;
      onScroll();
    });
  }, { passive: true });
  onScroll();

  if (toTop) {
    toTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  /* -------------------------------------------------------------- 검색 */
  var form = document.getElementById('search-form');
  var input = document.getElementById('search-input');
  var statusEl = document.getElementById('search-status');
  var resultsEl = document.getElementById('search-results');
  if (!form || !input || !statusEl || !resultsEl) return;

  var index = null;
  var params = new URLSearchParams(window.location.search);
  var initial = (params.get('q') || '').trim();
  input.value = initial;

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function norm(s) {
    return String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  function tokenize(q) {
    return norm(q).split(' ').filter(Boolean);
  }

  function score(item, tokens) {
    var title = norm(item.title);
    var tags = norm((item.tags || []).join(' '));
    var desc = norm([item.description, item.excerpt, item.category].join(' '));
    var hay = title + ' ' + tags + ' ' + desc;
    var s = 0;
    for (var i = 0; i < tokens.length; i++) {
      var t = tokens[i];
      if (hay.indexOf(t) === -1) return 0;
      if (title.indexOf(t) !== -1) s += 4;
      if (tags.indexOf(t) !== -1) s += 3;
      s += 1;
    }
    return s;
  }

  function dateLabel(iso) {
    var d = new Date(String(iso) + 'T00:00:00');
    if (isNaN(d.getTime())) return String(iso || '');
    var m = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    return m[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear();
  }

  function card(item) {
    var media = item.cover
      ? '<a class="card-media" href="' + esc(item.url) + '" tabindex="-1" aria-hidden="true">' +
        '<img src="/' + esc(item.cover) + '" alt="" width="1200" height="630" loading="lazy" decoding="async"></a>'
      : '';
    return '<article class="card">' + media +
      '<div class="card-body">' +
      '<a class="pill pill-' + esc(item.catSlug) + '" href="/category/' + esc(item.catSlug) + '/">' + esc(item.category) + '</a>' +
      '<h3 class="card-title"><a href="' + esc(item.url) + '">' + esc(item.title) + '</a></h3>' +
      '<p class="card-excerpt">' + esc(item.excerpt) + '</p>' +
      '<div class="meta"><time datetime="' + esc(item.date) + '">' + esc(dateLabel(item.date)) + '</time>' +
      '<span class="dot">·</span><span>' + esc(item.readingMinutes) + ' min read</span></div>' +
      '</div></article>';
  }

  function render(q) {
    var tokens = tokenize(q);
    if (!tokens.length) {
      statusEl.textContent = 'Search titles, summaries and tags.';
      resultsEl.innerHTML = '';
      return;
    }
    var hits = index.map(function (item) {
      return { item: item, s: score(item, tokens) };
    }).filter(function (x) { return x.s > 0; }).sort(function (a, b) { return b.s - a.s; });

    statusEl.textContent = hits.length
      ? hits.length + ' result' + (hits.length === 1 ? '' : 's') + " for '" + q + "'"
      : "No results for '" + q + "'. Try another keyword.";
    resultsEl.innerHTML = hits.map(function (x) { return card(x.item); }).join('');
  }

  function syncUrl(q) {
    try {
      var url = new URL(window.location.href);
      if (q) url.searchParams.set('q', q); else url.searchParams.delete('q');
      window.history.replaceState(null, '', url.toString());
    } catch (e) { /* ignore */ }
  }

  var timer = null;
  input.addEventListener('input', function () {
    window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      var q = input.value.trim();
      syncUrl(q);
      if (index) render(q);
    }, 120);
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var q = input.value.trim();
    syncUrl(q);
    if (index) render(q);
  });

  fetch('/search-index.json')
    .then(function (r) { return r.json(); })
    .then(function (data) {
      index = data;
      render(initial);
      if (initial) input.focus();
    })
    .catch(function () {
      statusEl.textContent = 'Could not load the search index. Please try again shortly.';
    });
})();
