// Run with Node and Playwright Chromium. All network requests are intercepted.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const site = 'https://lsacommand.com';
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const events = [];
    await page.exposeFunction('record', name => events.push(name));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin === site &amp;&amp; ['/audit/', '/book/', '/booked/', '/lsa-tracking.js'].includes(url.pathname)) {
        return route.fulfill({path:path.join(root, url.pathname, url.pathname.endsWith('/') ? 'index.html' : '')});
      }
      if (url.origin === 'https://cal.com') return route.fulfill({contentType:'text/html',body:'<body>Mock calendar</body>'});
      if (url.hostname === 'www.googletagmanager.com') return route.fulfill({contentType:'application/javascript',body:`
        const layer = window.dataLayer = window.dataLayer || [];
        function observe(args) { if (args[0] === 'event') record(args[1]); }
        layer.forEach(observe);
        const push = layer.push.bind(layer);
        layer.push = function(args) { observe(args); return push(args); };
      `});
      return route.abort();
    });
    const visit = url => page.goto(site + url);
    async function send(uid, status = 'ACCEPTED') {
      const frame = page.frames().find(f => f.url().startsWith('https://cal.com/'));
      await frame.evaluate(({uid,status}) => {
        const booking = {uid,status};
        parent.postMessage({fullType:'CAL::bookingSuccessfulV2',data:booking},'https://lsacommand.com');
        for (const [type,data] of [['bookingSuccessfulV2',booking],['bookingSuccessful',{booking}]]) {
          parent.postMessage({originator:'CAL',detail:{type,data}},'https://lsacommand.com');
        }
      }, {uid,status});
      await page.waitForTimeout(150);
    }
    const count = () => events.filter(n => n === 'booking_complete').length;
    await visit('/booked/');
    await page.reload();
    await visit('/audit/');
    await page.click('[data-cta="audit-hero-book"]');
    await page.waitForURL('**/book/**');
    assert.deepEqual(events,['book_cta_click']);
    await send('pending','PENDING');
    await send('');
    assert.equal(count(),0);
    await send('one');
    await page.waitForURL('**/booked/**');
    assert.equal(count(),1);
    await visit('/book/');
    await send('one');
    assert.equal(count(),1);
    await send('two');
    assert.equal(count(),2);
    await visit('/audit/?lsa_test=1');
    await page.click('[data-cta="audit-hero-book"]');
    await page.waitForURL('**/book/**');
    await send('test');
    await page.waitForURL('**/booked/**');
    assert.deepEqual(events,['book_cta_click','booking_complete','booking_complete']);
    assert.equal(events.filter(n => n === 'generate_lead').length,0);
    await visit('/book/?lsa_test=0');
    await page.evaluate(() => Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}}));
    await send('three');
    await page.waitForURL('**/booked/**');
    assert.equal(count(),3);
    console.log('Passed',events);
  } finally { await browser.close(); }
})().catch(err => {console.error(err); process.exitCode = 1;});
