# Flow 002 — Frontend Tailwind CSS 3 Compilation Pipeline

## Entry Point
- **Dev & Build Entry Point:** `frontend/index.html` loads `frontend/src/main.jsx`.
- **Stylesheet Entry Point:** `frontend/src/main.jsx` imports `frontend/src/index.css`, triggering Vite's CSS + PostCSS pipeline.
- **CLI Entry Points:** `npm run dev` (`vite`), `npm run build` (`vite build`), `npm run preview` (`vite preview`).

---

## Execution Order (Entry → Outcome)

1. **`frontend/index.html` → `frontend/src/main.jsx`**
   - Vite resolves `<script type="module" src="/src/main.jsx">` and executes `import './index.css'`.
2. **Vite CSS Loader → PostCSS (`frontend/postcss.config.js`)**
   - Vite loads `frontend/postcss.config.js` (ESM `export default`) and runs the configured PostCSS plugins in order on `frontend/src/index.css`.
3. **PostCSS Plugin 1: `tailwindcss` (`tailwindcss@^3.4.19`)**
   - Reads `frontend/tailwind.config.js` (ESM `export default`, `darkMode: "class"`).
   - Scans content globs `./index.html` and `./src/**/*.{js,jsx,ts,tsx}` to extract all referenced utility classes across pages, components, and contexts.
   - Expands `@tailwind base;` (Tailwind Preflight) followed by the custom `@layer base { ... }` rules (`:root`, `html`, `*`, `body`, `#root`, `code`, `a`, `::selection`).
   - Expands `@tailwind components;` and `@tailwind utilities;` (all scanned spacing, color, opacity, gradient, shadow, blur, focus ring, and responsive utilities) strictly after base styles.
4. **PostCSS Plugin 2: `autoprefixer` (`autoprefixer@^10.4.22`)**
   - Adds required vendor prefixes (such as `-webkit-backdrop-filter`) based on Browserslist rules.
5. **Vite Output**
   - In development (`npm run dev`): injects transformed CSS via HMR.
   - In production (`npm run build`): minifies and writes the compiled stylesheet to `frontend/dist/assets/index-<hash>.css` and injects `<link rel="stylesheet">` into `frontend/dist/index.html`.

---

## Call Graph

```text
frontend/index.html
  └── frontend/src/main.jsx
        └── import './index.css'
              └── Vite CSS Pipeline
                    └── PostCSS (frontend/postcss.config.js)
                          ├── tailwindcss (v3.4.19)
                          │     ├── loads frontend/tailwind.config.js (ESM)
                          │     ├── scans ./index.html & ./src/**/*.{js,jsx,ts,tsx}
                          │     ├── expands @tailwind base + @layer base { ... }
                          │     ├── expands @tailwind components
                          │     └── expands @tailwind utilities
                          └── autoprefixer (v10.x)
                                └── emits vendor-prefixed CSS
                                      └── Vite dev HMR / frontend/dist/assets/index-<hash>.css
```

---

## What Changed in This Cycle

- **`frontend/package.json`**: Removed `@tailwindcss/postcss` (`^4.1.17`) and downgraded `tailwindcss` from `^4.1.17` to `^3.4.19` (retaining existing `postcss` and `autoprefixer` devDependencies).
- **`frontend/postcss.config.js`**: Replaced `'@tailwindcss/postcss': {}` with `tailwindcss: {}` and `autoprefixer: {}`.
- **`frontend/tailwind.config.js`**: Converted `module.exports` to ESM `export default` with JSDoc type annotation and added `"./index.html"` to `content`.
- **`frontend/src/index.css`**: Wrapped global base element resets/rules inside `@layer base { ... }` so they emit cleanly inside `@tailwind base` before utility classes.
- **`frontend/README.md`** & **`.github/setup.md`**: Updated Tailwind CSS version references from `4` to `3`.
- **`decisions.md`** & **`docs/flows/002-tailwind-v3-css-pipeline.md`**: Recorded the architectural decision and CSS compilation execution flow.
