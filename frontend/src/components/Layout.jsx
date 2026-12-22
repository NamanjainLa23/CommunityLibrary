import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useApp } from "../context/app";
import { clearToken } from "../services/auth";
import { Count } from "./ui";

const ICONS = {
  discover: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Zm9 16-4-4",
  library: "M5 4v16M9 4v16M13 5l5 15",
  add: "M12 5v14M5 12h14",
  activity: "M7 7h11l-3-3M17 17H6l3 3",
  communities: "M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm-6 9a6 6 0 0 1 12 0m1-15a3 3 0 0 1 0 6m2 3a6 6 0 0 1 3 6",
  bell: "M6 17V11a6 6 0 1 1 12 0v6l2 2H4l2-2Zm4 4h4",
};

const Icon = ({ name }) => (
  <svg aria-hidden viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={ICONS[name]} />
  </svg>
);

export default function Layout() {
  const { me, counts } = useApp();
  const navigate = useNavigate();
  const items = [
    { to: "/discover", icon: "discover", label: "Discover" },
    { to: "/library", icon: "library", label: "My shelf" },
    { to: "/add", icon: "add", label: "Add" },
    { to: "/activity", icon: "activity", label: "Loans", count: counts.lending },
    { to: "/communities", icon: "communities", label: "Groups", count: counts.communities },
  ];

  const logout = () => {
    clearToken();
    navigate("/login");
  };

  return (
    <div className="min-h-screen md:flex">
      <aside className="hidden w-60 shrink-0 bg-gradient-to-b from-[#2b1d3a] to-[#5b1f54] text-white md:block">
        <div className="sticky top-0 flex h-screen flex-col p-4">
          <p className="mb-6 px-3 font-serif text-xl">Community Library</p>
          <nav className="space-y-1">
            {[...items, { to: "/notifications", icon: "bell", label: "Notifications", count: counts.unread }].map((i) => (
              <NavLink key={i.to} to={i.to} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${isActive ? "bg-white text-ink" : "text-white/80 hover:bg-white/10 hover:text-white"}`}>
                <Icon name={i.icon} /> <span className="flex-1">{i.label}</span>
                {i.count > 0 && <Count n={i.count} />}
              </NavLink>
            ))}
          </nav>
          <div className="mt-auto border-t border-white/20 px-3 pt-3 text-sm">
            <p className="truncate font-medium">{me?.username}</p>
            <button onClick={logout} className="mt-1 text-white/70 hover:text-white">Log out</button>
          </div>
        </div>
      </aside>

      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-page px-4 py-3 md:hidden">
        <span className="font-serif text-lg">Community Library</span>
        <div className="flex items-center gap-4">
          <NavLink to="/notifications" aria-label={`Notifications, ${counts.unread} unread`} className="relative p-1">
            <Icon name="bell" />
            {counts.unread > 0 && <span className="absolute -right-2 -top-1"><Count n={counts.unread} /></span>}
          </NavLink>
          <button onClick={logout} className="text-sm text-muted">Log out</button>
        </div>
      </header>

      <main className="min-w-0 flex-1 px-4 pb-28 pt-5 md:px-8 md:pb-10 md:pt-8">
        <div className="mx-auto max-w-5xl"><Outlet /></div>
      </main>

      <nav className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-5 border-t border-line bg-page pb-[env(safe-area-inset-bottom)] md:hidden">
        {items.map((i) => (
          <NavLink key={i.to} to={i.to} className={({ isActive }) => `relative flex flex-col items-center gap-0.5 py-2 text-[11px] ${isActive ? "font-semibold text-accent" : "text-muted"}`}>
            <Icon name={i.icon} />
            {i.label}
            {i.count > 0 && <span className="absolute right-3 top-0.5"><Count n={i.count} /></span>}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
