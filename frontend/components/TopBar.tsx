"use client";

import { RefreshCw, SlidersHorizontal } from "lucide-react";
import Link from "next/link";

interface TopBarProps {
  onEdit: () => void;
  onRefresh: () => void;
  loading?: boolean;
}

export default function TopBar({ onEdit, onRefresh, loading }: TopBarProps) {
  return (
    <header className="topbar">
      <h1>Your job matches</h1>
      <div className="topbar-actions">
        <Link href="/account">Account</Link>
        <button
          className="icon-btn"
          onClick={onRefresh}
          title="Refresh data from backend"
          aria-label="Refresh data"
          disabled={loading}
        >
          <RefreshCw size={18} className={loading ? "spin" : ""} />
        </button>
        <button className="primary" onClick={onEdit}>
          <SlidersHorizontal size={18} />
          Edit preferences
        </button>
      </div>
    </header>
  );
}
