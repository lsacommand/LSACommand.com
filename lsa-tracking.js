/*
 * LSA Command conversion tracking (GA4 G-CSQW3SMTL4).
 *
 * KPI: booked walkthroughs on https://lsacommand.com/book/, attributed to the post that sent them.
 *
 * Booking convention for every page on the site:
 *   - Every "book" CTA links to /book/ (absolute https://lsacommand.com/book/ is fine) and carries
 *     data-cta="<where-on-the-page>". Blog CTA blocks also carry data-cta-position (top, mid, end, sticky).
 *   - Pages do NOT add their own click listener for booking links. This file handles all of it.
 *
 * Events sent from here:
 *   book_cta_click : a visitor clicks any booking link.  params: cta_position, cta_location, post_slug
 *   contact_click  : a visitor taps a call (tel:) or text (sms:) link.  params: method, cta_location, post_slug
 *   book_sticky_dismiss : the visitor closed the sticky booking bar.
 * Events sent from /book/ and /booked/ (see those pages):
 *   generate_lead + booking_complete : a booking is confirmed (mark generate_lead as a key event).
 *
 * First and last campaign touches are kept for 90 days in localStorage, with sessionStorage
 * as a fallback. Untagged traffic from YouTube and X uses a source derived from the referrer host.
 * CTA location and post slug are carried separately to the booking page.
 */
(function () {
  'use strict';

  var BOOKING_PATTERN = /^(https?:\/\/(www\.)?lsacommand\.com)?\/(book|discovery)\/?(\?|#|$)/;
  var UTM_KEYS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'];
  var FIRST_TOUCH_KEY = 'lsa-first-touch-v2';
  var LAST_TOUCH_KEY = 'lsa-last-touch-v1';
  var ORIGIN_KEY = 'lsa-book-origin';
  var NINETY_DAYS = 90 * 24 * 60 * 60 * 1000;

  function readJSON(key) {
    for (var name of ['localStorage', 'sessionStorage']) {
      try {
        var value = window[name].getItem(key);
        if (value !== null) return JSON.parse(value);
      } catch (_) {}
    }
    return null;
  }

  function writeJSON(key, value) {
    for (var name of ['localStorage', 'sessionStorage']) {
      try { window[name].setItem(key, JSON.stringify(value)); return; } catch (_) {}
    }
  }

  // post_slug: the blog slug on /blog/<slug>/, otherwise a short page key (home, pricing, agencies...).
  function postSlug(pathname) {
    var p = (pathname || window.location.pathname).replace(/\/index\.html$/, '/');
    var m = p.match(/^\/blog\/([^\/]+)\/?$/);
    if (m) return m[1];
    var key = p.replace(/^\/|\/$/g, '').replace(/\//g, '_').replace(/\.html$/, '');
    return key || 'home';
  }
  window.lsaPostSlug = postSlug;

  function campaignValue(value) {
    // Accept campaign labels and omit values shaped like email addresses, URLs or phone numbers.
    if (typeof value !== 'string') return '';
    value = value.trim();
    if (!/^[a-z0-9][a-z0-9 _-]{0,99}$/i.test(value) || /^\d[\d _-]{6,}$/.test(value)) return '';
    return value;
  }

  function campaignSource(value) {
    var source = value.toLowerCase();
    if (/^(youtube|(?:www\.|m\.)?youtube\.com|youtu\.be)$/.test(source)) return 'youtube';
    if (/^(x|(?:www\.|mobile\.)?(?:x\.com|twitter(?:\.com)?)|t\.co)$/.test(source)) return 'x';
    return campaignValue(value);
  }

  function utms(params) {
    var values = {};
    UTM_KEYS.forEach(function (key) {
      var raw = params[key] || '';
      var value = key === 'utm_source' && typeof raw === 'string' ? campaignSource(raw.trim()) : campaignValue(raw);
      if (value) values[key] = value;
    });
    return values;
  }

  function referrerSource() {
    try {
      var host = new URL(document.referrer).hostname;
      if (/(^|\.)(youtube\.com|youtu\.be)$/.test(host)) return 'youtube';
      if (/(^|\.)(x\.com|t\.co|twitter\.com)$/.test(host)) return 'x';
    } catch (_) {}
    return '';
  }

  function recentTouch(key) {
    var touch = readJSON(key);
    return touch && touch.ts && Date.now() - touch.ts <= NINETY_DAYS ? touch : null;
  }

  var here = new URLSearchParams(window.location.search);
  var firstTouch = recentTouch(FIRST_TOUCH_KEY);
  var lastTouch = recentTouch(LAST_TOUCH_KEY) || firstTouch;
  var incoming = utms(Object.fromEntries(UTM_KEYS.map(function (key) { return [key, here.get(key)]; })));
  if (!UTM_KEYS.some(function (key) { return here.has(key); })) {
    var source = referrerSource();
    if (source) incoming.utm_source = source;
  }
  if (Object.keys(incoming).length) {
    lastTouch = Object.assign({ ts: Date.now(), landing: postSlug() }, incoming);
    writeJSON(LAST_TOUCH_KEY, lastTouch);
    if (!firstTouch) {
      firstTouch = lastTouch;
      writeJSON(FIRST_TOUCH_KEY, firstTouch);
    }
  }

  function attribution() {
    var first = utms(firstTouch || {});
    var last = utms(lastTouch || {});
    var params = Object.assign({}, last);
    UTM_KEYS.forEach(function (key) {
      if (first[key]) params['first_' + key] = first[key];
      if (last[key]) params['last_' + key] = last[key];
    });
    return params;
  }

  window.lsaGetBookingAttribution = function () {
    var origin = readJSON(ORIGIN_KEY);
    if (origin && Date.now() - origin.ts > 864e5) origin = null;
    return Object.assign(attribution(), {
      post_slug: campaignValue(here.get('post_slug') || (origin && origin.post_slug)) || (document.referrer ? 'unknown_referrer' : 'direct'),
      cta_position: campaignValue(here.get('cta_position') || (origin && origin.cta_position)) || 'direct'
    });
  };

  function send(name, params) {
    params.post_slug = params.post_slug || postSlug();
    params.page_path = window.location.pathname;
    params.link_location = params.cta_location;
    params.transport_type = 'beacon';
    Object.assign(params, attribution());
    if (typeof window.gtag === 'function') window.gtag('event', name, params);
  }

  function locationOf(link) {
    if (link.dataset && link.dataset.cta) return link.dataset.cta;
    var section = link.closest('[id]');
    return section ? section.id : 'page';
  }
  function positionOf(link, where) {
    if (link.dataset && link.dataset.ctaPosition) return link.dataset.ctaPosition;
    if (/nav|header/.test(where)) return 'nav';
    if (/footer/.test(where)) return 'footer';
    if (/sticky/.test(where)) return 'sticky';
    if (/hero|early|start|top/.test(where)) return 'top';
    if (/mid/.test(where)) return 'mid';
    return 'inline';
  }

  // Keep CTA context separate from UTMs so internal navigation never creates a campaign touch.
  function decorate(link, slug, position) {
    var url;
    try { url = new URL(link.href, window.location.href); } catch (_) { return; }
    url.searchParams.set('post_slug', slug);
    url.searchParams.set('cta_position', position);
    link.href = url.toString();
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[href]');
    if (!link) return;
    var href = link.getAttribute('href') || '';
    var where = locationOf(link);
    var slug = postSlug();

    if (href.indexOf('sms:') === 0) {
      send('contact_click', { method: 'sms', cta_location: where, post_slug: slug });
    } else if (href.indexOf('tel:') === 0) {
      send('contact_click', { method: 'call', cta_location: where, post_slug: slug });
    } else if (BOOKING_PATTERN.test(href) && !/^\/book(ed)?\//.test(window.location.pathname)) {
      var position = positionOf(link, where);
      writeJSON(ORIGIN_KEY, { post_slug: slug, cta_position: position, cta_location: where, ts: Date.now() });
      decorate(link, slug, position);
      send('book_cta_click', { cta_position: position, cta_location: where, post_slug: slug });
      try { window.sessionStorage.setItem('lsa-sticky-clicked', '1'); } catch (_) {}
    }
  }, true);

  // Sticky booking bar (blog posts): shows after the top CTA scrolls away, hides while any other
  // in-article booking CTA or the footer is on screen, and stays closed for 7 days once dismissed.
  function initSticky() {
    var bar = document.querySelector('[data-lsa-sticky]');
    if (!bar || !('IntersectionObserver' in window)) return;
    var DISMISS_KEY = 'lsa-sticky-dismissed';
    var dismissed = readJSON(DISMISS_KEY);
    if (dismissed && Date.now() - dismissed < 7 * 24 * 60 * 60 * 1000) return;
    try { if (window.sessionStorage.getItem('lsa-sticky-clicked')) return; } catch (_) {}
    var top = document.querySelector('[data-lsa-cta="top"]');
    var watched = Array.prototype.slice.call(document.querySelectorAll('[data-lsa-cta], article a[data-cta-position], .site-footer'));
    var visible = new Set();
    var pastTop = !top;
    function update() {
      var show = pastTop && visible.size === 0;
      bar.hidden = !show;
      document.body.classList.toggle('has-book-sticky', show);
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) visible.add(e.target); else visible.delete(e.target);
        if (e.target === top) pastTop = !e.isIntersecting && e.boundingClientRect.top < 0;
      });
      update();
    });
    watched.forEach(function (el) { if (!bar.contains(el)) io.observe(el); });
    var close = bar.querySelector('[data-lsa-sticky-close]');
    if (close) close.addEventListener('click', function () {
      writeJSON(DISMISS_KEY, Date.now());
      io.disconnect();
      bar.hidden = true;
      document.body.classList.remove('has-book-sticky');
      send('book_sticky_dismiss', { cta_location: 'sticky-dismiss' });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initSticky); else initSticky();
})();

// Screenshot lightbox (click or tap to expand) on every page.
(function () {
  if (window.__lsaLightbox || document.querySelector('script[src^="/lightbox.js"]')) return;
  var s = document.createElement('script'); s.src = '/lightbox.js?v=1'; s.defer = true; document.head.appendChild(s);
})();
