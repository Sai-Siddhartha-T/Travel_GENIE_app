# Frontend Audit (`reports/FRONTEND-AUDIT.md`)

**Stack:** React 19 · TypeScript 5.7 · Vite 6.4.6 · React Router 7 · TanStack Query 5 · Tailwind CSS 3 · Framer Motion 12 · GSAP 3.15 · Three.js / R3F / Drei · `50` `.ts`/`.tsx` files · `4` pages (`LandingPage`, `PlanTripPage`, `CommandCentrePage`, `ApprovalsPage`).

## Build, Typecheck & Security
- `npm run typecheck` (`tsc --noEmit`): **`EXIT 0`** (`task-6753.log`).
- `npm run build` (`tsc -b && vite build`): **`EXIT 0` (`27.39s`, `2,148` modules)**; non-blocking chunk-size warning (`index` bundle `1,275.69 kB`, gzip `319.67 kB`).
- `npm audit --omit=dev --audit-level=high`: **`0 vulnerabilities`** (`EXIT 0`, `task-6535.log`).
- Exposed key check: `VITE_GOOGLE_MAPS_BROWSER_API_KEY` empty; `0` `AIza` keys in `dist/` or Vite dev HTML.
- **Missing tooling (`NOT IMPLEMENTED`):** No Vitest/Jest/Testing Library unit tests and no ESLint script in `frontend/package.json` (`dev`, `build`, `preview`, `typecheck` only).

## Live Chrome Findings (`http://127.0.0.1:5173/`, `ca88df5a`)
- **`0` console errors, `0` console warnings, `100/100` network requests `200`/`304`**.
- **Works cleanly:** 50 cities loaded, Browse drawer search (`Jaipur`) & tag (`Beaches` → `11`), mode switching (`Explore One City`, `Multi-City`, `City to City`), `Pune → Hyderabad` 6-step wizard (zero refresh, AI Auto-Fill 12 stops), CHITRAGUPT dock live screen awareness (`"what is on my screen?"`).
- **Fixed in `edaa387d`:**
  - `P2-7`: Added `←` / `→` reorder buttons to Multi-City stop bar on `LandingPage.tsx`.
  - `P3-1`: Added `scrollIntoView({ behavior: "smooth" })` when Browse drawer opens + higher contrast filter pills.
  - `P2-6` / `P3-4`: Added extra bottom safe padding in `LandingPage.tsx` and tightened mobile corner offset in `ChitraguptDock.tsx`.
- **Remaining minor defects:**
  - `P3-2`: Chrome DevTools accessibility flagged `8` form fields missing `id` or `name` (in wizard/inner panels; `os-origin`, `os-dest`, `os-city-search` already have both).
  - `P3-3`: Landlocked destinations (e.g., Hyderabad) still show generic `"Beaches"` / `"Mountains"` interest chips.
  - **Code splitting:** `index` chunk >1.2 MB (Three.js/vendor splitting opportunity).
  - **Localization:** 12-language dropdown renders cleanly; full translation parity across all 12 languages + Urdu RTL has no automated regression test.
  - **Re-verification note:** Post-`edaa387d` mobile `390×844` visual re-capture in Chrome has not yet been re-run after the padding tweak.
