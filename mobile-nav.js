/* LSA Command mobile menu (shared by every page). Opens a dropdown of the main pages on screens up to 1023px wide.
 * The header markup differs between page types, so the menu is built here from one list. The page's own header
 * button (Book / audit CTA) is copied into the menu so CTA text, link and data-cta always match the header.
 * The only per-page markup is the stylesheet + script include in <head> (scripts/mobile_nav.py adds or checks it, and
 * scripts/check_seo.py fails when a served page with a header does not include it). A header with data-mnav-own
 * (the /setup/ page) keeps its own links in the menu instead of the site list.
 * Without JavaScript the original header is left alone. */
(function () {
  var root = document.documentElement;
  root.classList.add('mnav-js');
  var MENU = [
    ['Home', '/'], ['Agencies', '/agencies/'], ['What you get', '/what-you-get/'], ['Pricing', '/pricing/'],
    ['Case studies', '/case-studies/'], ['Industries', '/industries/'], ['Notes and notifications', '/lsa-notes-and-notifications/'],
    ['Free tools', '/tools/'], ['LSA Account Health Grader', '/tools/lsa-account-health-grader/'], ['Resources', '/resources/'], ['Blog', '/blog/']
  ];
  var CTA_SEL = 'a.button, a.btn-primary, a.nav-button, a[data-cta="nav-book"], a[data-cta="header"], a[data-cta="nav-audit"], a[data-cta$="-audit"], a[data-cta$="-start"]';
  function norm(p) { return (p || '').replace(/index\.html$/, '').replace(/([^\/])$/, '$1/'); }
  /* Desktop (1280px and wider): one extra link in the existing header nav, styled by copying a sibling link, so the grader is
   * reachable on every header variant without a markup change per page. Below 1280px it is hidden (the header would crowd). */
  function addDesktopLink(nav) {
    var href = '/tools/lsa-account-health-grader/';
    if (nav.querySelector('a[href="' + href + '"]')) return;
    var links = [].slice.call(nav.querySelectorAll(':scope > a'));
    var plain = links.filter(function (a) { return !a.matches(CTA_SEL) && a.getAttribute('href') === '/pricing/'; })[0] || links.filter(function (a) { return !a.matches(CTA_SEL); })[0];
    if (!plain) return;
    var a = plain.cloneNode(false);
    a.setAttribute('href', href); a.removeAttribute('data-cta'); a.removeAttribute('aria-current'); a.textContent = 'LSA Account Health Grader';
    if (norm(location.pathname) === href) a.setAttribute('aria-current', 'page');
    a.className = (plain.className || '').split(/\s+/).filter(function (c) {
      return c && c !== 'mnav-desk' && !/^(hidden|(sm|md|lg|xl):(inline|inline-block|inline-flex))$/.test(c);
    }).concat('mnav-desk').join(' ');
    var tools = links.filter(function (l) { return l.getAttribute('href') === '/tools/'; })[0];
    var blog = links.filter(function (l) { return l.getAttribute('href') === '/blog/'; })[0];
    var after = tools || blog;
    if (after) after.parentNode.insertBefore(a, after.nextSibling);
    else nav.insertBefore(a, links.filter(function (l) { return l.matches(CTA_SEL); })[0] || null);
  }
  function build() {
    var header = document.querySelector('header');
    var nav = header && (header.querySelector('nav[aria-label="Main navigation"]') || header.querySelector('nav'));
    if (!header || !nav) { root.classList.remove('mnav-js'); return; }
    if (header.querySelector('.mnav-toggle')) return;
    var own = header.hasAttribute('data-mnav-own');
    if (!own) addDesktopLink(nav);
    var cta = nav.querySelector(CTA_SEL);
    var items = own ? [].slice.call(nav.querySelectorAll('a')).filter(function (a) { return a !== cta && a.getAttribute('href'); }).map(function (a) { return [a.textContent.trim(), a.getAttribute('href')]; }) : MENU;
    var here = norm(location.pathname);
    header.classList.add('mnav-header');
    if (window.getComputedStyle(header).position === 'static') header.classList.add('mnav-rel');
    nav.classList.add('mnav-orig');
    var panel = document.createElement('nav');
    panel.id = 'mnav-panel'; panel.className = 'mnav-panel'; panel.hidden = true; panel.setAttribute('aria-label', 'Mobile menu');
    var list = document.createElement('ul'); list.className = 'mnav-list';
    items.forEach(function (it) {
      var li = document.createElement('li'), a = document.createElement('a');
      a.href = it[1]; a.textContent = it[0];
      if (norm(it[1]) === here) a.setAttribute('aria-current', 'page');
      li.appendChild(a); list.appendChild(li);
    });
    panel.appendChild(list);
    var ctaHref = cta && cta.getAttribute('href');
    if (ctaHref) {
      var c = document.createElement('a');
      c.className = 'mnav-cta'; c.setAttribute('href', ctaHref); c.textContent = cta.textContent.trim();
      ['data-cta', 'data-audit-app', 'target', 'rel'].forEach(function (k) { if (cta.hasAttribute(k)) c.setAttribute(k, cta.getAttribute(k)); });
      panel.appendChild(c);
    }
    var btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'mnav-toggle';
    btn.setAttribute('aria-expanded', 'false'); btn.setAttribute('aria-controls', 'mnav-panel');
    btn.innerHTML = '<span class="mnav-sr">Menu</span><svg class="mnav-ico" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false"><path class="mnav-bars" d="M4 7h16M4 12h16M4 17h16"/><path class="mnav-x" d="M6 6l12 12M18 6L6 18"/></svg>';
    var scrim = document.createElement('div');
    scrim.className = 'mnav-scrim'; scrim.setAttribute('aria-hidden', 'true');
    nav.parentNode.appendChild(btn);
    header.appendChild(panel);
    document.body.appendChild(scrim);
    var mq = window.matchMedia('(max-width: 1023px)');
    function fit() { panel.style.maxHeight = Math.max(160, window.innerHeight - header.getBoundingClientRect().bottom) + 'px'; }
    function set(open, focusBtn) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      panel.hidden = !open;
      root.classList.toggle('mnav-open', open);
      if (open) fit();
      if (!open && focusBtn) btn.focus();
    }
    function isOpen() { return btn.getAttribute('aria-expanded') === 'true'; }
    btn.addEventListener('click', function () { set(!isOpen()); });
    panel.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('a')) set(false); });
    scrim.addEventListener('click', function (e) { e.preventDefault(); set(false); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && isOpen()) { e.preventDefault(); set(false, true); }
    });
    header.addEventListener('focusout', function (e) {
      if (isOpen() && e.relatedTarget && !header.contains(e.relatedTarget)) set(false);
    });
    window.addEventListener('resize', function () { if (isOpen()) fit(); });
    (mq.addEventListener ? mq.addEventListener.bind(mq, 'change') : mq.addListener.bind(mq))(function () { if (!mq.matches) set(false); });
  }
  try {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { try { build(); } catch (e) { root.classList.remove('mnav-js'); } });
    else build();
  } catch (e) { root.classList.remove('mnav-js'); }
})();
