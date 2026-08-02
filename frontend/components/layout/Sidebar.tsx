"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Brain,
  FileText,
  Search,
  TrendingUp,
  Package,
  Activity,
  LayoutDashboard,
  ChevronRight,
  Upload,
} from "lucide-react";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/",               label: "Dashboard",        icon: LayoutDashboard },
  { href: "/products",       label: "Products",         icon: Package },
  { href: "/upload",         label: "Upload Reviews",   icon: Upload },
  { href: "/themes",         label: "Theme Analytics",  icon: BarChart3 },
  { href: "/trends",         label: "Trend Analytics",  icon: TrendingUp },
  { href: "/evidence",       label: "Evidence Explorer",icon: Search },
  { href: "/executive",      label: "Executive Summary",icon: FileText },
  { href: "/ask",            label: "Ask AI",           icon: Brain },
  { href: "/health",         label: "System Health",    icon: Activity },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside
      className="w-64 min-h-screen bg-havells-dark text-white flex flex-col"
      aria-label="Main navigation"
    >
      {/* Brand header */}
      <div className="px-6 py-5 border-b border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-havells-red rounded-md flex items-center justify-center">
            <Brain size={16} className="text-white" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-bold leading-tight">Havells</p>
            <p className="text-xs text-white/60 leading-tight">Insight OS</p>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1" aria-label="Sidebar navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors group",
                isActive
                  ? "bg-havells-red text-white"
                  : "text-white/70 hover:bg-white/10 hover:text-white"
              )}
              aria-current={isActive ? "page" : undefined}
            >
              <Icon size={16} aria-hidden="true" />
              <span className="flex-1">{item.label}</span>
              {isActive && (
                <ChevronRight size={14} className="opacity-60" aria-hidden="true" />
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-6 py-4 border-t border-white/10">
        <p className="text-xs text-white/40">
          Evidence-grounded AI
          <br />
          No hallucination guarantee
        </p>
      </div>
    </aside>
  );
}
