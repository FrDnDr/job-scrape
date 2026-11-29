"use client";

import { useState } from "react";
import Link from "next/link";
import { CareerSummaryAction, JobExplorer, MarketIntel, MetricsBar, Sidebar, TopBar } from "../components";
import Onboarding from "../components/Onboarding";
import { useDashboard } from "../lib/hooks/useDashboard";
import type { NavSection, ResumeProfile, SearchPreferences } from "../lib/types";

interface Setup {
  profile: ResumeProfile;
  search: SearchPreferences;
  revision: number;
}

function Dashboard({ setup, onEdit }: { setup: Setup; onEdit: (search: SearchPreferences) => void }) {
  const [activeSection, setActiveSection] = useState<NavSection>("jobs");
  const dashboard = useDashboard(setup.profile, setup.search);

  function scrollToSection(section: NavSection) {
    setActiveSection(section);
    document.getElementById(section)?.scrollIntoView({ behavior: "smooth" });
  }

  return (
    <main className="shell">
      <Sidebar active={activeSection} onNavigate={scrollToSection} />
      <section className="workspace">
        <TopBar onEdit={() => onEdit(dashboard.search)} onRefresh={() => dashboard.loadData()} loading={dashboard.loading} />
        {dashboard.metrics.length > 0 && <MetricsBar items={dashboard.metrics} />}
        <div className="content-grid">
          <div className="col-main" id="jobs">
            <JobExplorer
              jobs={dashboard.jobs}
              matches={dashboard.matches}
              search={dashboard.search}
              onSearch={dashboard.loadData}
              loading={dashboard.loading}
              error={dashboard.error}
            >
              {dashboard.jobs.length > 0 && (
                <CareerSummaryAction
                  key={dashboard.requestId}
                  profile={setup.profile}
                  jobs={dashboard.jobs}
                  topSkills={dashboard.analytics.top_skills}
                />
              )}
            </JobExplorer>
          </div>
          <div className="col-side">
            <MarketIntel
              skills={dashboard.analytics.top_skills}
              search={dashboard.search}
              listingCount={dashboard.jobs.length}
              loading={dashboard.loading}
              searchFailed={dashboard.error !== undefined}
            />
          </div>
        </div>
      </section>
    </main>
  );
}

export default function Page() {
  const [setup, setSetup] = useState<Setup | null>(null);
  const [editing, setEditing] = useState<SearchPreferences | null>(null);

  function complete(profile: ResumeProfile, search: SearchPreferences) {
    setSetup((previous) => ({ profile, search, revision: (previous?.revision ?? 0) + 1 }));
    setEditing(null);
  }

  return (
    <>
      {!setup && <Link className="onboarding-account" href="/account">Account</Link>}
      {setup && (
        <div hidden={Boolean(editing)}>
          <Dashboard key={setup.revision} setup={setup} onEdit={setEditing} />
        </div>
      )}
      {(!setup || editing) && (
        <Onboarding
          initialProfile={setup?.profile}
          initialSearch={editing ?? undefined}
          onComplete={complete}
          onCancel={editing ? () => setEditing(null) : undefined}
        />
      )}
    </>
  );
}
