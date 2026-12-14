// Tailwind build for the policy and support pages. Same theme they used with the Tailwind CDN script (3.4.17).
// Rebuild after changing classes on these pages: python3 scripts/build_css.py
module.exports = {
  content: ['./privacy-policy.html', './terms-of-service.html', './gdpr.html', './hipaa-compliance.html', './cookie-policy.html', './support.html', './mobile-nav.js', './lsa-tracking.js', './lightbox.js'],
  theme: {
      extend: {
          colors: {
              midnight: '#050505',
              electric: '#00F5D4',
              space: '#0a0a0a',
          },
          fontFamily: {
              sans: ['Inter', 'sans-serif'],
              heading: ['Outfit', 'sans-serif'],
          }
      }
  },
};
