import { Compass, Globe, Menu, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { SUPPORTED_LANGUAGES, useI18n, type LanguageCode } from "../../i18n/translations";
import { ChitraguptDock } from "../../features/chitragupt/components/ChitraguptDock";

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);

  const { pathname } = useLocation();
  const isFullBleed =
    pathname === "/" || pathname === "/plan" || pathname.startsWith("/trips/");
  const { lang, setLang, t } = useI18n();
  const tripMatch = pathname.match(/^\/trips\/([^/]+)/);
  const activeTripId =
    tripMatch?.[1] ??
    (typeof window !== "undefined" ? window.localStorage.getItem("tg_last_trip_id") : null);

  const navItems = [
    { to: "/", label: t.navDiscover },
    { to: "/plan", label: t.navPlan },
    ...(activeTripId
      ? [
          { to: `/trips/${activeTripId}/itinerary`, label: "Itinerary" },
          { to: `/trips/${activeTripId}/mobility`, label: "Mobility & Hotels" },
          { to: `/trips/${activeTripId}/routes`, label: "Route Planner" },
          { to: `/trips/${activeTripId}/assistant`, label: "AI Assistant" },
        ]
      : []),
    { to: "/observability", label: "Observability" },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-stone-950 text-slate-900">
      <header className="tg-glass-card sticky top-0 z-30 border-b border-white/60 bg-white/20 text-slate-950 shadow-[inset_0_-1px_0_rgba(15,23,42,0.12),0_4px_20px_rgba(15,23,42,0.1)] backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex shrink-0 items-center gap-2 whitespace-nowrap font-display text-lg font-bold tracking-tight text-slate-950">
            <Compass className="h-5 w-5 shrink-0 text-emerald-900" />
            <span>Travel-Genie</span>
          </Link>

          <div className="flex items-center gap-3">
            <nav className="hidden items-center gap-1.5 md:flex" aria-label="Primary navigation">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-1.5 text-sm font-bold transition-all ${
                      isActive
                        ? "border border-white/45 bg-white/35 text-slate-950 shadow-sm"
                        : "text-slate-900 hover:bg-white/25 hover:text-slate-950"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>

            <label className="inline-flex items-center gap-1.5 rounded-lg border border-white/40 bg-white/25 px-2.5 py-1 text-xs text-slate-950 backdrop-blur-sm">
              <Globe className="h-3.5 w-3.5 text-emerald-900" />
              <select
                id="tg-lang-select"
                name="language"
                aria-label="Select UI language"
                value={lang}
                onChange={(e) => setLang(e.target.value as LanguageCode)}
                className="max-w-[92px] bg-transparent text-xs font-bold text-slate-950 focus:outline-none sm:max-w-none"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code} className="bg-white text-slate-900">
                    {l.native} ({l.label})
                  </option>
                ))}
              </select>
            </label>
          </div>

          <button
            type="button"
            className="inline-flex shrink-0 items-center justify-center rounded-lg border border-white/50 bg-white/30 p-2 text-slate-950 hover:bg-white/60 md:hidden"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((prev) => !prev)}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <nav className="border-t border-white/50 bg-white/80 px-4 py-3 backdrop-blur-xl md:hidden" aria-label="Mobile navigation">
            <div className="flex flex-col gap-2">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-2 text-sm font-semibold ${
                      isActive ? "bg-emerald-700/15 text-emerald-800" : "text-slate-700 hover:bg-white/60 hover:text-slate-950"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
          </nav>
        )}
      </header>

      <main
        className={
          isFullBleed
            ? "w-full flex-1 p-0"
            : "mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8"
        }
      >
        <Outlet />
      </main>
      <ChitraguptDock />
    </div>
  );
}
