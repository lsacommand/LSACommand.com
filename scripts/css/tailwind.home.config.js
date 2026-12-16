// Tailwind build for the homepage. Same theme the page used with the Tailwind CDN script (3.4.17).
// Rebuild after changing classes on these pages: python3 scripts/build_css.py
module.exports = {
  // index.html inlines this built CSS (scripts/inline_home_css.py); skip those <style data-inline> blocks so the scan only sees the page's own markup.
  content: {
      files: ['./index.html', './mobile-nav.js', './lightbox.js', './lsa-tracking.js'],
      transform: { html: (c) => c.replace(/<style data-inline="[^"]*">[\s\S]*?<\/style>/g, '') },
  },
  theme: {
      extend: {
          colors: {
              midnight: '#050505',
              electric: '#00F5D4',
              space: '#0a0a0a',
              ink: '#0b1f33',
              navy: '#052536',
              teal: '#007b8d',
              aqua: '#04d9eb',
              mist: '#f6fbff',
              line: '#d9e7ed',
              muted: '#4b5d6b',
          },
          fontFamily: {
              sans: ['Inter', 'sans-serif'],
              heading: ['Outfit', 'sans-serif'],
          },
          animation: {
              'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
          }
      }
  },
};
