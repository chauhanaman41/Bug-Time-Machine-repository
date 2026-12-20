import evidence from '../../../docs/evidence/accuracy/conformance.json';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, Copy, Lock, ShieldCheck } from 'lucide-react';
import { ModuleIcon } from '../components/Brand';
import { Footer } from '../components/Footer';
import { Navbar } from '../components/Navbar';
import {
  BTM_MODULES,
  ECOSYSTEM_TECH,
  ECOSYSTEM_TILES_LEFT,
  ECOSYSTEM_TILES_RIGHT,
  FEATURED_EDITORIAL,
  SOLUTION_TABS,
} from '../data/btmData';
import {
  CoverArt,
  GlassIsoArt,
  HalftoneMatrix,
  HeroBeams,
  PixelGridArt,
} from '../components/Visuals';

const QUICKSTART_CMDS = [
  'git clone https://github.com/chauhanaman41/Bug-Time-Machine-repository.git',
  'bash scripts/demo.sh ui',
  'python btm_tui.py --plain',
];

export const LandingPage: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => {
  const [fullRun, setFullRun] = useState(false);
  const rows = Object.entries(evidence.projects).filter(([, r]) => r.full_mismatches > 0);
  const totalCount = rows.reduce((sum,[,r]) => sum + r.full_mismatches, 0);
  const sampleCount = rows.reduce((sum,[,r]) => sum + r.sample_mismatches, 0);
  const [activeTab, setActiveTab] = useState<'capture' | 'reconstruct' | 'verify'>('capture');
  const [editorialTab, setEditorialTab] = useState<'whatIsNew' | 'reviews'>('whatIsNew');
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const currentSolution = SOLUTION_TABS.find((t) => t.id === activeTab) ?? SOLUTION_TABS[0];
  const currentEditorial = FEATURED_EDITORIAL[editorialTab];
  const captureMods = BTM_MODULES.filter((m) => m.pillar === 'capture');
  const replayMods = BTM_MODULES.filter((m) => m.pillar === 'replay');

  const copyCommand = (cmd: string) => {
    navigator.clipboard?.writeText(cmd).catch(() => {});
    setCopiedCmd(cmd);
    window.setTimeout(() => setCopiedCmd(null), 1600);
  };

  return (
    <div style={{ background: 'var(--bg-canvas-primary)', minHeight: '100vh' }}>
      <Navbar onOpenSearch={onOpenSearch} />

      <main style={{ overflowX: "clip" }}>
        {/* 1. Announcement Bar + Centered Hero */}
        <section className="hero-section">
          <HeroBeams />
          <div className="container hero-content">
            <div className="announcement-pill">
              <span className="pill-badge">Compiler 1.2</span>
              <span>
                New benchmark · Four JSON parsers, 281 public cases
              </span>
              <Link to="/docs/docs-evidence-accuracy-review" className="btn btn-white btn-sm">
                Read results <span className="arrow-shift">→</span>
              </Link>
            </div>

            <h1 className="h1-hero" style={{ maxWidth: 920 }}>
              Reproduce bugs without{' '}
              <br />
              collecting raw user data
            </h1>

            <p className="lead-dark" style={{ maxWidth: 680 }}>
              Record approved signals on Linux. Rebuild a failing request with synthetic inputs.
              Verify it in an isolated worker before sharing the report.
            </p>

            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 14, marginTop: 4 }}>
              <Link to="/docs" className="btn btn-white btn-lg">
                Explore developer docs <span className="arrow-shift">→</span>
              </Link>
              <Link to="/gates" className="btn btn-outline-dark btn-lg">
                View gate status
              </Link>
            </div>

            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: 11.5,
                color: 'var(--text-on-dark-muted)',
                letterSpacing: '0.04em',
              }}
            >
              Local prototype · Linux amd64 · Optional AWS control plane
            </span>
          </div>
        </section>

        <section className="benchmark" aria-labelledby="benchmark-title">
          <div className="container benchmark-layout">
            <div>
              <p className="eyebrow">Evidence / 01</p>
              <h2 className="h2-section" id="benchmark-title">What did the tests catch?</h2>
              <p>Compare a random sample with a full pass through JSONTestSuite.
                Each bar counts departures from the suite’s expected behavior.</p>
              <Link className="link-arrow" to="/docs/docs-evidence-accuracy-review">Read the test method →</Link>
            </div>
            <div className="bench-panel">
              <div role="group" aria-label="Inputs per parser">
                {[false,true].map(full => <button key={String(full)} type="button"
                  aria-pressed={fullRun === full} onClick={() => setFullRun(full)}>
                  {full ? 'All 281 inputs' : '95 random inputs'}
                </button>)}
              </div>
              <div aria-live="polite" aria-atomic="true">
                <strong>{fullRun ? totalCount : sampleCount} of {totalCount} deviations reached</strong>
                {rows.map(([name, {sample_mismatches: hits, full_mismatches: total}]) =>
                  <div key={name} className="bench-row">
                    <span>{name === 'rapidjson' ? 'python-rapidjson' : name}</span><span>{fullRun ? total : hits} / {total}</span>
                    <progress aria-label={name} value={fullRun ? total : hits} max={total}/>
                  </div>)}
                <small>orjson and simplejson matched every label. Several deviations can share one cause.</small>
              </div>
            </div>
          </div>
          <div className="container bench-note">
            <strong>Separate replay benchmark</strong>
            <span>206 of 360 synthetic incidents reproduced the target symptom (57.2%). Production accuracy remains unknown.</span>
            <Link to="/gates">Open gates →</Link>
          </div>
        </section>
        <section className="section-deep" style={{ paddingBlock: '36px' }}>
          <div className="container logo-strip">
            {ECOSYSTEM_TECH.map(name => <span key={name} className="logo-word">{name}</span>)}
          </div>
        </section>

        {/* 4. Alternating 50/50 Product Splits (Z-Pattern) */}
        <section className="section-dark">
          <div className="container" style={{ display: 'flex', flexDirection: 'column', gap: 104 }}>
            {/* Row A: Text Left / 3D Visual Right */}
            <div className="split-50">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: 13,
                    fontWeight: 600,
                    color: '#E5E7EB',
                  }}
                >
                  <ModuleIcon module="recorder" size={16} /> Flight Recorder &amp; Privacy Engine
                </span>
                <h2 className="h2-section">Fail-open capture guarded by four allowlist gates</h2>
                <p className="body-dark">
                  Pure ASGI middleware reads approved structural fields directly from Pydantic{' '}
                  <code>__dict__</code> storage and emits bounded Unix datagrams authenticated with{' '}
                  <code>SO_PASSCRED</code>. Requests never wait on the recorder, and raw user
                  bodies never enter the IPC socket.
                </p>
                <p className="body-dark">
                  The{' '}
                  <Link
                    to="/docs/docs-reproduction-12-privacy-engine-spec"
                    className="inline-link-dark"
                  >
                    default-deny privacy compiler
                  </Link>{' '}
                  enforces finite SRPD codes, exact allowed feature sets, and{' '}
                  <Link
                    to="/docs/docs-reproduction-13-replay-capsule-spec"
                    className="inline-link-dark"
                  >
                    three-layer SHA-256 digests
                  </Link>{' '}
                  before a signed capsule hits disk.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 6 }}>
                  <Link
                    to="/docs/docs-recorder-08-flight-recorder-spec"
                    className="btn btn-white"
                  >
                    Learn more
                  </Link>
                  <Link to="/docs/submission" className="btn btn-ghost-dark">
                    Try local demo <span className="arrow-shift">→</span>
                  </Link>
                </div>
              </div>
              <GlassIsoArt variant="capture" />
            </div>

            {/* Row B: 3D Visual Left / Text Right */}
            <div className="split-50 reverse">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: 13,
                    fontWeight: 600,
                    color: '#E5E7EB',
                  }}
                >
                  <ModuleIcon module="replay" size={16} /> Docker Verifier &amp; Control Plane
                </span>
                <h2 className="h2-section">Isolated 5/5 replay with least-privilege IAM</h2>
                <p className="body-dark">
                  Reconstructed candidates execute inside digest-pinned <code>linux/amd64</code>{' '}
                  containers with <code>--network none</code>, read-only rootfs, dropped Linux
                  capabilities, <code>uid=10001</code>, and <code>NoNewPrivs=1</code>. Passing
                  requires four persistent repeats plus a fresh container execution and fixed-build
                  clearance.
                </p>
                <p className="body-dark">
                  When synced to AWS,{' '}
                  <Link to="/docs/docs-backend-17-aws-backend-spec" className="inline-link-dark">
                    five AWS_IAM API routes
                  </Link>{' '}
                  isolate apps, KMS P-256 signs outer envelopes via DIGEST mode, and{' '}
                  <Link
                    to="/docs/docs-evidence-m3-multirole-authz-2026-12-20"
                    className="inline-link-dark"
                  >
                    28/28 live authz checks
                  </Link>{' '}
                  verified cross-app rejection before teardown.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 6 }}>
                  <Link
                    to="/docs/docs-reproduction-15-replay-engine-spec"
                    className="btn btn-white"
                  >
                    Learn more
                  </Link>
                  <Link to="/gates#api" className="btn btn-ghost-dark">
                    Inspect API routes <span className="arrow-shift">→</span>
                  </Link>
                </div>
              </div>
              <GlassIsoArt variant="replay" />
            </div>

            {/* Row C: Text Left / Halftone Dot-Matrix Right */}
            <div className="split-50">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: 13,
                    fontWeight: 600,
                    color: '#E5E7EB',
                  }}
                >
                  <ModuleIcon module="reconstruct" size={16} /> Structural Evidence &amp; Ambiguity
                </span>
                <h2 className="h2-section">Measure collisions honestly instead of guessing</h2>
                <p className="body-dark">
                  Privacy-preserving buckets intentionally trade away raw precision. When two
                  distinct behaviors collapse to the same capsule signature,{' '}
                  <Link to="/docs/docs-replay-ambiguity" className="inline-link-dark">
                    AMB-01 ambiguity analysis
                  </Link>{' '}
                  flags the collision and ranks candidate derived facts for human review—never
                  auto-expanding the policy allowlist.
                </p>
                <p className="body-dark">
                  Read the paired ten-seed{' '}
                  <Link to="/docs/docs-evidence-accuracy-review" className="inline-link-dark">
                    Compiler 1.2 accuracy report
                  </Link>{' '}
                  covering threshold rules, periodic triggers, negative controls (0/360 false
                  matches), and exact failure counts.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 6 }}>
                  <Link to="/docs/docs-evidence-accuracy-review" className="btn btn-white">
                    Read accuracy report
                  </Link>
                  <Link to="/docs/accuracy-improvement" className="btn btn-ghost-dark">
                    Research memo <span className="arrow-shift">→</span>
                  </Link>
                </div>
              </div>
              <HalftoneMatrix />
            </div>
          </div>
        </section>

        {/* 5. Interactive Tabbed Solutions Showcase */}
        <section className="section-dark" style={{ borderTop: '1px solid var(--border-dark-subtle)' }}>
          <div className="container">
            <div style={{ maxWidth: 680, marginBottom: 32 }}>
              <p className="eyebrow">Workflow</p>
              <h2 className="h2-section" style={{ marginBottom: 14 }}>
                End-to-end evidence without blind trust
              </h2>
              <p className="body-dark">
                Three explicit boundaries separate live application handling, synthetic candidate
                discovery, and isolated verification.
              </p>
            </div>

            <div className="tab-bar" role="tablist" aria-label="BTM Workflow Stages">
              {SOLUTION_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === tab.id}
                  className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                  onClick={() => setActiveTab(tab.id)}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <div className="tab-panel-stage" key={currentSolution.id} role="tabpanel">
              <div className="split-50">
                <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                  <h3 className="h3-feature">{currentSolution.title}</h3>
                  <p className="body-dark">{currentSolution.description}</p>
                  <ul
                    style={{
                      margin: 0,
                      paddingLeft: 18,
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 10,
                      color: 'var(--text-on-dark-lead)',
                      fontSize: 14.5,
                    }}
                  >
                    {currentSolution.bullets.map((b) => (
                      <li key={b}>{b}</li>
                    ))}
                  </ul>
                  <div style={{ marginTop: 8 }}>
                    <Link to={currentSolution.ctaTo} className="btn btn-white">
                      {currentSolution.ctaLabel} <span className="arrow-shift">→</span>
                    </Link>
                  </div>
                </div>
                <GlassIsoArt variant={currentSolution.visual} />
              </div>
            </div>
          </div>
        </section>

        {/* 6. Two-Pillar Architecture Matrix + Aligned Product Strip */}
        <section className="section-dark" style={{ background: '#08090C' }}>
          <div className="container">
            <div style={{ textAlign: 'center', maxWidth: 680, margin: '0 auto 48px' }}>
              <p className="eyebrow">Architecture</p>
              <h2 className="h2-section" style={{ marginBottom: 14 }}>
                Two pillars, seven modular subsystems
              </h2>
              <p className="body-dark">
                Keep local recording completely decoupled from isolated replay and optional cloud
                control-plane storage.
              </p>
            </div>

            <div className="pillars-grid">
              <Link to="/docs/docs-recorder-08-flight-recorder-spec" className="pillar-card">
                <div className="pillar-banner pillar-banner-primary">
                  <span className="pillar-badge-icon" aria-hidden="true">
                    <ShieldCheck size={17} />
                  </span>
                  <h3 style={{ fontSize: 28, fontWeight: 700, margin: 0, letterSpacing: '-0.02em' }}>
                    Local Capture &amp; Privacy
                  </h3>
                </div>
                <p className="body-dark">
                  Non-blocking ASGI hooks, authenticated Unix datagrams, adaptive ring buffering,
                  four-gate allowlists, canonical P-256 capsules, and the standalone operator console.
                </p>
                <span className="link-arrow">
                  Explore Pillar 1 specs <span className="arrow-shift">→</span>
                </span>
              </Link>

              <Link to="/docs/docs-reproduction-15-replay-engine-spec" className="pillar-card">
                <div className="pillar-banner pillar-banner-secondary">
                  <span className="pillar-badge-icon" aria-hidden="true">
                    <Lock size={17} />
                  </span>
                  <h3 style={{ fontSize: 28, fontWeight: 700, margin: 0, letterSpacing: '-0.02em' }}>
                    Replay &amp; Control Plane
                  </h3>
                </div>
                <p className="body-dark">
                  Hypothesis Compiler 1.2 under BudgetLedger, network-disabled Docker workers with
                  5/5 verification, oracle-gated regression export, and the 5-route AWS_IAM backend.
                </p>
                <span className="link-arrow">
                  Explore Pillar 2 specs <span className="arrow-shift">→</span>
                </span>
              </Link>
            </div>

            <div className="pillar-products-strip">
              <div className="subproduct-row">
                {captureMods.map((m) => (
                  <Link key={m.key} to={`/docs/${m.docSlug}`} className="subproduct-item">
                    <ModuleIcon module={m.key} size={18} />
                    <div>
                      <div style={{ fontSize: 14, fontWeight: 600, color: '#FFFFFF' }}>{m.name}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-on-dark-muted)' }}>
                        {m.shortTag}
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
              <div className="subproduct-row">
                {replayMods.map((m) => (
                  <Link key={m.key} to={`/docs/${m.docSlug}`} className="subproduct-item">
                    <ModuleIcon module={m.key} size={18} />
                    <div>
                      <div style={{ fontSize: 14, fontWeight: 600, color: '#FFFFFF' }}>{m.name}</div>
                      <div style={{ fontSize: 12, color: 'var(--text-on-dark-muted)' }}>
                        {m.shortTag}
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 7. Ecosystem Asymmetric Bento Wall */}
        <section className="section-dark">
          <div className="container">
            <div className="eco-wall">
              <div className="tile-cluster" aria-hidden="true">
                {ECOSYSTEM_TILES_LEFT.map((t) => (
                  <div key={t.label} className={`eco-tile ${t.hero ? 'hero' : ''}`}>
                    {t.module && <ModuleIcon module={t.module} size={t.hero ? 28 : 18} />}
                    <span>{t.label}</span>
                  </div>
                ))}
              </div>

              <div style={{ textAlign: 'center' }}>
                <p className="eyebrow">Specs &amp; Toolchain</p>
                <h2 className="h2-section" style={{ marginBottom: 14 }}>
                  Measured on open standards
                </h2>
                <p className="body-dark">
                  Every claim maps back to a numbered specification, Draft 2020-12 JSON schema,
                  checked-in test suite, or sanitized evidence record.
                </p>
                <div style={{ display: 'flex', justifyContent: 'center', gap: 22, marginTop: 18, flexWrap: 'wrap' }}>
                  <Link to="/library" className="link-arrow">
                    Browse library <span className="arrow-shift">→</span>
                  </Link>
                  <Link to="/gates" className="link-arrow">
                    Gate matrix <span className="arrow-shift">→</span>
                  </Link>
                </div>

                <div className="stat-row">
                  <div>
                    <div className="stat-value">25</div>
                    <div className="stat-label">Numbered specs</div>
                  </div>
                  <div>
                    <div className="stat-value">68</div>
                    <div className="stat-label">Local tests passed</div>
                  </div>
                  <div>
                    <div className="stat-value">103/180</div>
                    <div className="stat-label">Guided discovery</div>
                  </div>
                </div>
              </div>

              <div className="tile-cluster right" aria-hidden="true">
                {ECOSYSTEM_TILES_RIGHT.map((t) => (
                  <div key={t.label} className={`eco-tile ${t.hero ? 'hero' : ''}`}>
                    {t.module && <ModuleIcon module={t.module} size={t.hero ? 28 : 18} />}
                    <span>{t.label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 8. Gates & Verification Split */}
        <section className="section-dark" style={{ borderTop: '1px solid var(--border-dark-subtle)' }}>
          <div className="container">
            <div className="split-50">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                <p className="eyebrow">Verification &amp; Limits</p>
                <h2 className="h2-section">Clear pass criteria, zero inflated claims</h2>
                <p className="body-dark">
                  Local H0–H5 checks pass and live M3 multi-role IAM verification passed 28/28 before
                  full teardown. G8 performance qualification on bare-metal Ubuntu 24.04 and formal
                  M4 privacy policy sign-off remain openly marked unfinished.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 18, marginTop: 6 }}>
                  <Link to="/gates" className="btn btn-white">
                    Inspect gate matrix <span className="arrow-shift">→</span>
                  </Link>
                  <Link to="/docs/docs-limitations" className="inline-link-dark" style={{ fontSize: 14, fontWeight: 600 }}>
                    View ADR-043 &amp; limits →
                  </Link>
                </div>
              </div>
              <PixelGridArt />
            </div>
          </div>
        </section>

        {/* 9. Tabbed Resources & Editorial Grid (52% / 48%) */}
        <section className="section-dark" style={{ background: '#08090C' }}>
          <div className="container">
            <p className="eyebrow">Evidence &amp; Reports</p>
            <h2 className="h2-section" style={{ marginBottom: 20 }}>
              Latest verified runs &amp; engineering reviews
            </h2>

            <div className="tab-bar" role="tablist" aria-label="Editorial categories">
              <button
                type="button"
                role="tab"
                aria-selected={editorialTab === 'whatIsNew'}
                className={`tab-btn ${editorialTab === 'whatIsNew' ? 'active' : ''}`}
                onClick={() => setEditorialTab('whatIsNew')}
              >
                What&apos;s new
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={editorialTab === 'reviews'}
                className={`tab-btn ${editorialTab === 'reviews' ? 'active' : ''}`}
                onClick={() => setEditorialTab('reviews')}
              >
                Reviews &amp; research
              </button>
            </div>

            <div className="editorial-grid" key={editorialTab}>
              <Link to={`/docs/${currentEditorial.lead.slug}`} className="editorial-lead-card">
                <div style={{ borderRadius: 12, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.1)' }}>
                  <CoverArt
                    module={currentEditorial.lead.module}
                    eyebrow={currentEditorial.lead.dateLabel}
                    aspect="16 / 10"
                  />
                </div>
                <div className="meta-upper" style={{ color: 'var(--text-on-dark-muted)' }}>
                  {currentEditorial.lead.dateLabel}
                </div>
                <h3 className="h4-card" style={{ fontSize: 22, color: '#FFFFFF' }}>
                  {currentEditorial.lead.title}
                </h3>
                <p className="body-dark">{currentEditorial.lead.summary}</p>
              </Link>

              <div className="editorial-list">
                {currentEditorial.items.map((item) => (
                  <Link key={item.slug} to={`/docs/${item.slug}`} className="editorial-item">
                    <div style={{ width: 132, height: 84 }}>
                      <CoverArt module={item.module} eyebrow={item.dateLabel} aspect="16 / 10" compact />
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                      <span className="meta-upper" style={{ fontSize: 10.5, color: 'var(--text-on-dark-muted)' }}>
                        {item.dateLabel}
                      </span>
                      <strong style={{ fontSize: 15, color: '#FFFFFF', lineHeight: 1.32 }}>
                        {item.title}
                      </strong>
                      <span style={{ fontSize: 13.5, color: 'var(--text-on-dark-secondary)', lineHeight: 1.45 }}>
                        {item.summary}
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 10. Pre-Footer CTA & Honest Local Quickstart Strip */}
        <section className="section-dark" style={{ borderTop: '1px solid var(--border-dark-subtle)' }}>
          <div className="container">
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 24,
                paddingBottom: 40,
              }}
            >
              <div style={{ maxWidth: 620 }}>
                <h2 className="h2-section" style={{ marginBottom: 12 }}>
                  Inspect the repository or run locally
                </h2>
                <p className="body-dark">
                  Zero telemetry, zero accounts required. Run the standalone console on any Python
                  3.10+ machine or launch the connected demo on Linux amd64 with Docker.
                </p>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
                <Link to="/docs/submission" className="btn btn-primary btn-lg">
                  Reviewer quickstart
                </Link>
                <a
                  href="https://github.com/chauhanaman41/Bug-Time-Machine-repository"
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-white btn-lg"
                >
                  Open GitHub <span className="arrow-ext">↗</span>
                </a>
              </div>
            </div>

            <div
              style={{
                borderTop: '1px solid rgba(255,255,255,0.10)',
                paddingTop: 32,
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
                gap: 16,
              }}
            >
              {QUICKSTART_CMDS.map((cmd, idx) => (
                <div
                  key={cmd}
                  style={{
                    background: '#0F1014',
                    border: '1px solid rgba(255,255,255,0.14)',
                    borderRadius: 8,
                    padding: '14px 16px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="meta-upper" style={{ fontSize: 10.5, color: 'var(--text-on-dark-muted)' }}>
                      Step {idx + 1} · Local Shell
                    </span>
                    <button
                      type="button"
                      onClick={() => copyCommand(cmd)}
                      className="btn btn-ghost-dark"
                      style={{ padding: '4px 8px', fontSize: 12, color: '#B8BDC9' }}
                    >
                      {copiedCmd === cmd ? (
                        <>
                          <Check size={13} color="#00CA8E" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy size={13} /> Copy
                        </>
                      )}
                    </button>
                  </div>
                  <code
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: 12.5,
                      color: '#E5E7EB',
                      overflowWrap: 'anywhere',
                    }}
                  >
                    {cmd}
                  </code>
                </div>
              ))}
            </div>
            <p style={{ fontSize: 12, color: 'var(--text-on-dark-muted)', marginTop: 14 }}>
              This static site has no signup form, backend database, or browser-side recorder.
              Hosting blueprint for AWS S3 + CloudFront is bundled under <code>web/aws-hosting/</code>.
            </p>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
};
