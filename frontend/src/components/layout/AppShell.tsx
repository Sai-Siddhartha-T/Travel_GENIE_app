import { Compass, Globe, Menu, Moon, Sun, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { SUPPORTED_LANGUAGES, useI18n, type LanguageCode } from "../../i18n/translations";

type ThemeMode = "dark" | "light";

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [theme, setTheme] = useState<ThemeMode>(() => {
    if (typeof window === "undefined") return "dark";
    const saved = window.localStorage.getItem("tg_theme");
    return saved === "light" ? "light" : "dark";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
    if (typeof window !== "undefined") {
      window.localStorage.setItem("tg_theme", theme);
    }
  }, [theme]);

  const { pathname } = useLocation();
  const isFullBleed =
    pathname === "/" || pathname === "/plan" || pathname.startsWith("/trips/");
  const { lang, setLang, t } = useI18n();
  const navItems = [
    { to: "/", label: t.navDiscover },
    { to: "/plan", label: t.navPlan },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink transition-colors duration-200">
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5 font-display text-lg font-semibold tracking-tight text-ink">
            <Compass className="h-6 w-6 text-accent" />
            <span>Travel-Genie</span>
          </Link>

          <div className="flex items-center gap-3">
            <nav className="hidden items-center gap-6 md:flex" aria-label="Primary navigation">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `text-sm font-medium transition-colors ${
                      isActive ? "text-accent" : "text-ink-muted hover:text-ink"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>

            <button
              type="button"
              onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-muted/60 px-2.5 py-1 text-xs font-medium text-ink transition-colors hover:border-accent"
            >
              {theme === "dark" ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-amber-400" />
                  <span className="hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-accent" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              )}
            </button>

            <label className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-muted/60 px-2 py-1 text-xs text-ink">
              <Globe className="h-3.5 w-3.5 text-accent" />
              <select
                aria-label="Select UI language"
                value={lang}
                onChange={(e) => setLang(e.target.value as LanguageCode)}
                className="bg-transparent text-xs font-medium text-ink focus:outline-none"
              >
                {SUPPORTED_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code} className="bg-surface text-ink">
                    {l.native} ({l.label})
                  </option>
                ))}
              </select>
            </label>
          </div>

          <button
            type="button"
            className="inline-flex items-center justify-center rounded-lg p-2 text-ink-muted hover:bg-surface-muted hover:text-ink md:hidden"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((prev) => !prev)}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <nav className="border-t border-border bg-surface px-4 py-3 md:hidden" aria-label="Mobile navigation">
            <div className="flex flex-col gap-2">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-2 text-sm font-medium ${
                      isActive ? "bg-accent/10 text-accent" : "text-ink-muted hover:bg-surface-muted hover:text-ink"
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
    </div>
  );
}
