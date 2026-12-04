# UI refresh: what changed

Plain CSS/JS only. No new libraries, no build step.

- css/styles.css: warm design tokens (cream background, softer purple, peach/butter/mint accents), light sidebar,
  12px minimum text, 15px body, AA-contrast colours, focus-visible rings, skip link, skeleton + light animation,
  44px touch targets, 16px inputs on touch devices, prefers-reduced-motion support.
- css/landing.css, js/components/glow.js: warm landing colours.
- js/ui.js: icon() SVG set, skeleton() and load() (skeleton appears only after 120ms).
- js/main.js: SVG nav icons, aria-current, skip link, app-shell skeleton on first load.
- js/pages/*: each page declares its skeleton shape; emoji and decorative symbols removed.
- index.html: Plus Jakarta Sans, theme-color, meta description.

Tip: set USE_MOCK=false (already default) for production. Self-hosting the font is a recommended next step.

## Brand assets (assets/)
- logo-mark.svg: icon only. logo-full.svg: icon + TAiM wordmark (for light backgrounds).
- logo-full-white.svg: for dark backgrounds. favicon.svg + favicon.ico (root) + favicon-16/32.png.
- apple-touch-icon.png (180), icon-192.png, icon-512.png, app-icon.svg (full-bleed source). site.webmanifest in root.
- The wordmark is drawn as shapes (no font needed). The dot of the "i" is the AI sparkle.
Colours: violet #6552D9 to rose #B8528A, sparkle #FFE3A3, wordmark ink #2B2640.
