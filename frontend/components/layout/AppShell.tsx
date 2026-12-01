"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useAuth } from "@/hooks/useAuth";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", badge: null },
  { href: "/workspaces", label: "Workspaces", badge: null },
  { href: "/materials", label: "My Learning Materials", badge: "P3" },
  { href: "/subjects", label: "Explore Subjects", badge: null },
  { href: "/ai-teacher", label: "AI Teacher", badge: "P4" },
  { href: "/smart-tests", label: "Smart Tests", badge: "P5" },
  { href: "/revision", label: "My Revision Center", badge: "P6" },
  { href: "/study-plan", label: "Personalized Study Plan", badge: "P7" },
  { href: "/analytics", label: "Performance Analytics", badge: "P7" },
  { href: "/settings", label: "Settings & Profile", badge: null },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.consents_required.length > 0 || !user.onboarding_completed) {
      router.replace("/onboarding");
    }
  }, [loading, user, router]);

  if (loading || !user || user.consents_required.length > 0 || !user.onboarding_completed) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F5EFEC]">
        <div className="rounded-xl bg-white border border-[#D8C8C0] px-6 py-4 text-sm text-[#633D55] shadow-sm">
          Loading your learning space...
        </div>
      </div>
    );
  }

  function handleLogout() {
    logout();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#F5EFEC]">
      {/* Mobile Header */}
      <header className="md:hidden flex items-center justify-between bg-[#633D55] text-white px-4 py-3">
        <Link href="/dashboard" className="font-bold text-lg tracking-tight">
          SelfriseMind
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          className="rounded-lg border border-white/30 px-3 py-1 text-xs font-medium"
        >
          {mobileOpen ? "Close" : "Menu"}
        </button>
      </header>

      {/* Sidebar */}
      <aside
        className={`${
          mobileOpen ? "block" : "hidden"
        } md:flex md:w-64 md:flex-col md:shrink-0 bg-[#633D55] text-white`}
      >
        <div className="hidden md:block px-6 py-5 border-b border-white/15">
          <Link href="/dashboard" className="text-xl font-bold tracking-tight block">
            SelfriseMind
          </Link>
          <p className="text-xs text-[#D8C8C0] mt-0.5">Rise Into Your Potential</p>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-white text-[#633D55] font-semibold"
                    : "text-white/90 hover:bg-white/10"
                }`}
              >
                <span>{item.label}</span>
                {item.badge && (
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      active
                        ? "bg-[#899B86]/25 text-[#3F5D3C]"
                        : "bg-white/15 text-[#D8C8C0]"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 pb-14 border-t border-white/15">
          <div className="text-xs text-[#D8C8C0] truncate">
            {user.profile?.display_name ?? user.email}
          </div>
          <div className="text-[11px] text-white/70 truncate">{user.email}</div>
          <button
            type="button"
            onClick={handleLogout}
            className="mt-3 w-full rounded-lg border border-white/25 px-3 py-1.5 text-xs font-medium text-white hover:bg-white/10 cursor-pointer"
          >
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-5 md:p-8 overflow-y-auto">
        <div className="mx-auto max-w-5xl">{children}</div>
      </main>
    </div>
  );
}
