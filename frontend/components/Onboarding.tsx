"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { parseResumeText, uploadResumePdf } from "../lib/api";
import { DEFAULT_SEARCH } from "../lib/job-search";
import type { ResumeProfile, SearchPreferences } from "../lib/types";
import JobSearchFields from "./JobSearchFields";

type Step = "resume" | "experience" | "preferences";
const STEP_LABELS = { resume: "Résumé", experience: "Experience", preferences: "Job preferences" };

interface OnboardingProps {
  initialProfile?: ResumeProfile;
  initialSearch?: SearchPreferences;
  onComplete: (profile: ResumeProfile, search: SearchPreferences) => void;
  onCancel?: () => void;
}

export default function Onboarding({ initialProfile, initialSearch, onComplete, onCancel }: OnboardingProps) {
  const [step, setStep] = useState<Step>(initialProfile ? "experience" : "resume");
  const [profile, setProfile] = useState(initialProfile);
  const [mode, setMode] = useState<"upload" | "paste">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [years, setYears] = useState(initialProfile?.years_experience?.toString() ?? "");
  const [search, setSearch] = useState(initialSearch ?? DEFAULT_SEARCH);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    title.current?.focus();
  }, [step]);

  async function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    if (step === "resume") {
      const canParse = mode === "upload" ? file : text.trim();
      if (!canParse && profile) {
        setStep("experience");
        return;
      }
      setBusy(true);
      try {
        const parsed = mode === "upload" && file ? await uploadResumePdf(file) : await parseResumeText(text);
        if (!parsed.resume_text.trim()) {
          setError("No text was found in this résumé. Upload a text-based PDF or paste the text.");
          return;
        }
        setProfile(parsed);
        setYears(parsed.years_experience?.toString() ?? "");
        setStep("experience");
      } catch (error) {
        setError(error instanceof Error ? error.message : "Unable to read the résumé.");
      } finally {
        setBusy(false);
      }
    } else if (step === "experience") {
      setStep("preferences");
    } else if (profile) {
      onComplete({ ...profile, years_experience: years === "" ? null : Number(years) }, {
        ...search, query: search.query.trim(),
      });
    }
  }

  function back() {
    setError("");
    setStep(step === "preferences" ? "experience" : "resume");
  }

  const hasResumeInput = mode === "upload" ? Boolean(file) : Boolean(text.trim());

  return (
    <main className="onboarding">
      <section className="panel onboarding-panel" aria-labelledby="onboarding-title">
        <div className="onboarding-brand">CareerLens</div>
        <ol className="onboarding-steps" aria-label="Setup progress">
          {(Object.keys(STEP_LABELS) as Step[]).map((item) => (
            <li key={item} aria-current={step === item ? "step" : undefined}>{STEP_LABELS[item]}</li>
          ))}
        </ol>
        <form onSubmit={next} className="onboarding-form">
          {step === "resume" && (
            <>
              <h1 id="onboarding-title" ref={title} tabIndex={-1}>Add your résumé</h1>
              <p>We’ll use the skills in your résumé to rank job listings.</p>
              <div className="tab-bar" aria-label="Résumé input method">
                <button type="button" className={mode === "upload" ? "tab active" : "tab"} aria-pressed={mode === "upload"} onClick={() => setMode("upload")} disabled={busy}>Upload file</button>
                <button type="button" className={mode === "paste" ? "tab active" : "tab"} aria-pressed={mode === "paste"} onClick={() => setMode("paste")} disabled={busy}>Paste text</button>
              </div>
              {mode === "upload" ? (
                <label className="field-label">
                  Résumé file (PDF or TXT)
                  <input type="file" className="select" accept=".pdf,.txt" onChange={(event) => setFile(event.target.files?.[0] ?? null)} disabled={busy} />
                  {file && <small>{file.name}</small>}
                </label>
              ) : (
                <label className="field-label">
                  Résumé text
                  <textarea rows={6} className="resume-textarea" value={text} onChange={(event) => setText(event.target.value)} disabled={busy} />
                </label>
              )}
              {profile && !hasResumeInput && <p>Your current résumé will be reused.</p>}
            </>
          )}
          {step === "experience" && (
            <>
              <h1 id="onboarding-title" ref={title} tabIndex={-1}>Confirm your experience</h1>
              <label className="field-label">
                Years of experience
                <input type="number" className="select" min={0} max={80} step="any" value={years} onChange={(event) => setYears(event.target.value)} aria-describedby="experience-help" />
              </label>
              <p id="experience-help">Enter 0 if you’re just starting out. Leave it blank if you’re unsure.</p>
              {profile && profile.skills.length > 0 && (
                <ul className="skill-row onboarding-skills" aria-label="Skills found in your résumé">
                  {profile.skills.map((skill) => <li key={skill} className="skill-chip">{skill}</li>)}
                </ul>
              )}
            </>
          )}
          {step === "preferences" && (
            <>
              <h1 id="onboarding-title" ref={title} tabIndex={-1}>Choose your job preferences</h1>
              <p>Leave the role blank to see recent listings from the selected source.</p>
              <JobSearchFields value={search} onChange={setSearch} />
            </>
          )}
          {error && <p className="error-banner" role="alert">{error}</p>}
          <div className="onboarding-actions">
            {step !== "resume" && <button type="button" className="link-btn" onClick={back}>Back</button>}
            {onCancel && <button type="button" className="link-btn" onClick={onCancel} disabled={busy}>Cancel</button>}
            <button className="primary" type="submit" disabled={busy || (step === "resume" && !hasResumeInput && !profile)}>
              {busy ? "Reading résumé…" : step === "preferences" ? "Find matching jobs" : "Continue"}
            </button>
          </div>
        </form>
      </section>
    </main>
  );
}
