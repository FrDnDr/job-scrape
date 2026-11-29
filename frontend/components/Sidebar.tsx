"use client";

import { BriefcaseBusiness, ChartNoAxesColumnIncreasing } from "lucide-react";
import type { NavSection } from "../lib/types";

const NAV_ITEMS: { id: NavSection; label: string; Icon: React.ElementType }[] = [
  { id: "jobs", label: "Jobs", Icon: BriefcaseBusiness },
  { id: "market", label: "Search insights", Icon: ChartNoAxesColumnIncreasing },
];

interface SidebarProps {
  active: NavSection;
  onNavigate: (section: NavSection) => void;
}

export default function Sidebar({ active, onNavigate }: SidebarProps) {
  return (
    <aside className="sidebar" aria-label="Primary navigation">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">CL</div>
        <div>
          <strong>CareerLens</strong>
        </div>
      </div>

      <nav className="nav">
        {NAV_ITEMS.map(({ id, label, Icon }) => (
          <button
            key={id}
            className={`nav-btn${active === id ? " active" : ""}`}
            onClick={() => onNavigate(id)}
            aria-current={active === id ? "page" : undefined}
          >
            <Icon size={18} />
            {label}
          </button>
        ))}
      </nav>

    </aside>
  );
}
