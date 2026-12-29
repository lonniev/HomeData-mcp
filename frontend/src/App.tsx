import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Activity, Building2, ChartLine, House, Tag } from "lucide-react";
import { AppShell, SiteNav, matchesPath, useAppShell, useBalance, useDebugLog, type SiteNavClassNames } from "@tollbooth-dpyc/web/react";
import icon from "./assets/icon-96.png";
import HomesSwitcher from "./components/HomesSwitcher.tsx";
import { HomesProvider } from "./lib/homes.ts";
import Status from "./pages/Status.tsx";
import SignIn from "./pages/SignIn.tsx";
import { useT } from "./i18n/index.ts";

// Each page past the free front door is its own chunk, fetched the first time it opens.
const Home = lazy(() => import("./pages/Home.tsx"));
const History = lazy(() => import("./pages/History.tsx"));
const Prices = lazy(() => import("./pages/Prices.tsx"));
const Credits = lazy(() => import("./pages/Credits.tsx"));
const Profile = lazy(() => import("./pages/Profile.tsx"));
const Homes = lazy(() => import("./pages/Homes.tsx"));

const NAV: SiteNavClassNames = {
  root: "flex flex-wrap items-center gap-2",
  nav: "relative min-w-0 flex-1",
  list: "flex flex-wrap items-center gap-1",
  item: "chip",
  active: "chip chip-on",
  toggle: "chip",
  menu: "absolute left-0 right-0 top-full z-40 mt-1 rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] p-2 shadow-lg",
  menuItem: "chip w-full justify-start",
  menuItemActive: "chip chip-on w-full justify-start",
  end: "ml-auto flex flex-nowrap items-center gap-2",
  account: "relative",
  accountButton: "rounded-full",
  accountMenu:
    "absolute right-0 top-full z-40 mt-1 w-56 overflow-hidden rounded-xl border border-[var(--tb-line)] bg-[var(--tb-surface)] shadow-lg",
  accountHeader: "border-b border-[var(--tb-line)] px-3 py-2",
  accountHeading: "text-xs text-[var(--tb-muted)]",
  accountNpub: "break-all font-mono text-xs",
  accountLink: "block px-3 py-2 text-sm hover:bg-[var(--tb-surface-2)]",
  signOut: "block w-full px-3 py-2 text-left text-sm hover:bg-[var(--tb-surface-2)]",
};

/** Decorative night house. Empty alt: scenery, never a patron's home. */
function Backdrop() {
  return (
    <div className="site-backdrop" aria-hidden="true">
      <picture>
        <source srcSet="/hero.webp" type="image/webp" />
        <img src="/hero.jpg" alt="" width={1280} height={720} decoding="async" />
      </picture>
    </div>
  );
}

function Brand() {
  return (
    <Link to="/" className="mr-2 flex shrink-0 items-center gap-2 font-semibold tracking-tight">
      <img src={icon} alt="" width={32} height={32} className="rounded-lg" />
      <span>
        Home<span className="text-[var(--tb-accent)]">Data</span>
      </span>
    </Link>
  );
}

function Balance() {
  const t = useT();
  const { sats } = useBalance();
  return (
    <Link to="/wallet" className="chip" title={t("nav.wallet")}>
      {sats === null ? t("nav.wallet") : t("nav.balance", { sats: sats.toLocaleString() })}
    </Link>
  );
}

function Nav() {
  const t = useT();
  const { session } = useAppShell();
  const { pathname } = useLocation();
  const items = [
    { href: "/", label: t("nav.status"), icon: <Activity size={16} aria-hidden />, end: true },
    { href: "/home", label: t("nav.home"), icon: <House size={16} aria-hidden /> },
    { href: "/history", label: t("nav.history"), icon: <ChartLine size={16} aria-hidden /> },
    ...(session.signedIn ? [{ href: "/homes", label: t("nav.homes"), icon: <Building2 size={16} aria-hidden /> }] : []),
    { href: "/prices", label: t("nav.prices"), icon: <Tag size={16} aria-hidden /> },
  ];
  return (
    <header className="site-header border-b border-[var(--tb-line)] px-3 py-2 sm:px-4">
      <SiteNav
        brand={<Brand />}
        items={items}
        isActive={(href, item) => matchesPath(pathname, href, item.end)}
        renderLink={({ href, ...p }) => <Link to={href} {...p} />}
        trailing={
          session.signedIn ? (
            <>
              <HomesSwitcher />
              <Balance />
            </>
          ) : (
            <Link to="/signin" className="chip chip-accent">
              {t("nav.signIn")}
            </Link>
          )
        }
        account={
          session.signedIn
            ? { npub: session.npub, links: [{ href: "/profile", label: t("nav.profile") }, { href: "/wallet", label: t("nav.wallet") }], onSignOut: session.signOut }
            : undefined
        }
        classNames={NAV}
      />
    </header>
  );
}

function Footer() {
  const t = useT();
  const { status } = useAppShell();
  return (
    <footer className="site-footer border-t px-4 py-3 text-center text-xs">
      HomeData v{__APP_VERSION__} · {__BUILD_COMMIT__}
      {status?.version ? ` · MCP ${status.version}` : ""} · {t("app.footer")}
    </footer>
  );
}

/** Owners' pages: a stranger is sent to sign in, and comes back after. */
function Guard({ children }: { children: ReactNode }) {
  const { session } = useAppShell();
  const { pathname } = useLocation();
  return session.signedIn ? children : <Navigate to="/signin" replace state={{ from: pathname }} />;
}

function Site() {
  const t = useT();
  const { session, gate } = useAppShell();
  useDebugLog();
  return (
    <BrowserRouter>
      <HomesProvider>
      <div className="flex min-h-dvh flex-col">
        <Backdrop />
        <Nav />
        <main className="flex-1">
          <Suspense fallback={<p className="page muted text-sm">{t("app.loading")}</p>}>
            <Routes>
              <Route index element={<Status />} />
              <Route path="signin" element={session.signedIn ? <Navigate to="/home" replace /> : <SignIn gate={gate} />} />
              <Route path="prices" element={<Prices />} />
              <Route path="home" element={<Guard><Home /></Guard>} />
              <Route path="history" element={<Guard><History /></Guard>} />
              <Route path="homes" element={<Guard><Homes /></Guard>} />
              <Route path="wallet" element={<Guard><Credits /></Guard>} />
              <Route path="profile" element={<Guard><Profile /></Guard>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </main>
        <Footer />
      </div>
      </HomesProvider>
    </BrowserRouter>
  );
}

export default function App() {
  const t = useT();
  return (
    <AppShell theme="dark" gateOptions={{ welcome: t("app.welcome") }} signedOut={() => <Site />}>
      {() => <Site />}
    </AppShell>
  );
}
