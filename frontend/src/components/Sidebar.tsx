"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

const navItems = [
    { href: "/", label: "Dashboard", icon: "📊" },
    { href: "/episodes", label: "Episodes", icon: "🎙️" },
    { href: "/clips", label: "Clips", icon: "🎬" },
    { href: "/performance", label: "Performance", icon: "🎯" },
    { href: "/settings", label: "Settings", icon: "⚙️" },
];

export default function Sidebar() {
    const pathname = usePathname();
    const [collapsed, setCollapsed] = useState(false);

    return (
        <>
            <aside
                className={`fixed left-0 top-0 h-screen bg-[var(--bg-secondary)] border-r border-white/5 flex flex-col z-50 transition-all duration-300 ${collapsed ? "w-16" : "w-56"}`}
            >
                {/* Logo */}
                <div className="p-4 border-b border-white/5">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-500 flex items-center justify-center text-xl flex-shrink-0 shadow-lg shadow-emerald-500/20">
                            🎬
                        </div>
                        {!collapsed && (
                            <div>
                                <h1 className="font-bold text-lg">ReelMaker</h1>
                                <p className="text-xs text-[var(--text-muted)]">AI Viral Generator</p>
                            </div>
                        )}
                    </div>
                </div>

                {/* Navigation */}
                <nav className="flex-1 p-3">
                    <ul className="space-y-2">
                        {navItems.map((item) => {
                            const isActive = pathname === item.href ||
                                (item.href !== "/" && pathname.startsWith(item.href));

                            return (
                                <li key={item.href}>
                                    <Link
                                        href={item.href}
                                        className={`flex items-center gap-3 px-3 py-3 rounded-xl transition-all ${isActive
                                            ? "bg-[var(--primary)] text-white shadow-lg shadow-emerald-500/20"
                                            : "text-[var(--text-secondary)] hover:bg-white/5 hover:text-white"
                                            }`}
                                        title={collapsed ? item.label : undefined}
                                    >
                                        <span className="text-xl">{item.icon}</span>
                                        {!collapsed && <span className="font-medium">{item.label}</span>}
                                    </Link>
                                </li>
                            );
                        })}
                    </ul>
                </nav>

                {/* Collapse Button */}
                <div className="p-3 border-t border-white/5">
                    <button
                        onClick={() => setCollapsed(!collapsed)}
                        className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-white/5 hover:bg-white/10 transition-colors text-[var(--text-secondary)]"
                    >
                        {collapsed ? "→" : "← Collapse"}
                    </button>
                </div>
            </aside>

            {/* Spacer div to push content */}
            <div className={`flex-shrink-0 transition-all duration-300 ${collapsed ? "w-16" : "w-56"}`} />
        </>
    );
}
