import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, Copy, Lock, ShieldCheck } from 'lucide-react';
import { Footer } from '../components/Footer';
import { Navbar } from '../components/Navbar';
import { API_ROUTES, CLI_COMMANDS, GATE_ROWS, type GateRow } from '../data/btmData';

function badgeClass(status: GateRow['status']): string {
  if (status === 'PASS' || status === 'VERIFIED & TORN DOWN') return 'status-badge status-pass';
  if (status === 'PARTIAL' || status === 'USER-REPORTED') return 'status-badge status-partial';
  if (status === 'OPEN') return 'status-badge status-open';
  return 'status-badge status-muted';
}

export const GatesAndSpecsPage: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => {
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const copy = (text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {});
    setCopiedCmd(text);
    window.setTimeout(() => setCopiedCmd(null), 1500);
  };

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-canvas-primary)' }}>
      <Navbar onOpenSearch={onOpenSearch} />

      <main>
        {/* Template 4 Dark Split Hero + Floating Frosted Glass Widget */}
        <section className="section-dark" style={{ paddingTop: 72, paddingBottom: 72 }}>
          <div className="container">
            <div className="split-50">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                <p className="eyebrow">Qualification &amp; Reference</p>
                <h1 className="h1-hero" style={{ fontSize: 'clamp(36px, 4.8vw, 56px)' }}>
                  Verified evidence.
                  <br />
                  Explicit open gates.
                  <br />
                  Zero hidden caveats.
                </h1>
                <p className="body-dark">
                  Every milestone gate, live AWS authorization check, Docker isolation flag, CLI
                  command, and API contract is listed here exactly as observed in the repository.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 6 }}>
                  <a href="#gates-table" className="btn btn-primary btn-lg">
                    Inspect gate matrix
                  </a>
                  <Link to="/docs/docs-evidence-accuracy-review" className="btn btn-ghost-dark">
                    Read accuracy review <span className="arrow-shift">→</span>
                  </Link>
                </div>
              </div>

              <div className="layered-card-stage">
                <div className="layered-backdrop-panel">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span className="meta-upper" style={{ color: '#8C92A4' }}>
                      Replay Sandbox Profile · H3
                    </span>
                    <Lock size={16} color="#00CA8E" />
                  </div>
                  <div
                    style={{
                      fontFamily: 'var(--font-mono)',
                      fontSize: 13,
                      lineHeight: 1.85,
                      color: '#D1D5E0',
                    }}
                  >
                    <div>image: linux/amd64 digest-pinned</div>
                    <div>network: --network none</div>
                    <div>rootfs: --read-only --cap-drop ALL</div>
                    <div>identity: uid=10001 · NoNewPrivs=1</div>
                    <div>aws_env: zero injected credentials</div>
                  </div>
                </div>
                <div className="floating-glass-widget">
                  <div style={{ fontSize: 11, fontFamily: 'var(--font-mono)', color: '#00CA8E', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                    Isolated Run Verification
                  </div>
                  <div style={{ fontSize: 22, fontWeight: 700, color: '#FFFFFF', margin: '4px 0' }}>
                    5 / 5 Clean Repeats
                  </div>
                  <div style={{ fontSize: 12.5, color: '#B8BDC9' }}>
                    4 persistent + 1 fresh container · A→B→A reset cleared
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Dark Value Pillars */}
        <section className="section-dark" style={{ paddingTop: 12, paddingBottom: 48 }}>
          <div className="container">
            <div className="pillars-grid">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <ShieldCheck size={22} color="#4A8BFF" />
                <h2 className="h4-card" style={{ color: '#FFFFFF' }}>
                  No inflated milestone sign-offs
                </h2>
                <p className="body-dark">
                  The standalone console demo, draft BugsInPy policies, and unarchived EC2 logs are
                  explicitly separated from passed production gates.
                </p>
                <Link to="/docs/docs-limitations" className="link-arrow">
                  Read ADR-043 decisions <span className="arrow-shift">→</span>
                </Link>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <Lock size={22} color="#00CA8E" />
                <h2 className="h4-card" style={{ color: '#FFFFFF' }}>
                  Clean AWS teardown confirmed
                </h2>
                <p className="body-dark">
                  Live M3 single-role and 5-role cross-app authz checks ran against real Lambda,
                  DynamoDB, S3, KMS, and ECR—then tore down cleanly to avoid ongoing cost.
                </p>
                <Link to="/docs/docs-evidence-m3-multirole-authz-2026-12-20" className="link-arrow">
                  View 28/28 authz report <span className="arrow-shift">→</span>
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Dark 3-Column Proof Bento Grid */}
        <section className="section-dark" style={{ paddingTop: 24, paddingBottom: 80 }}>
          <div className="container">
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
                gap: 20,
              }}
            >
              {[
                {
                  label: 'Compiler 1.2 Blind Discovery',
                  value: '103 / 180',
                  note: 'Matched on both published & fresh 10-seed sets (0/360 false matches on negative controls).',
                },
                {
                  label: 'Live AWS Multi-Role Authz',
                  value: '28 / 28',
                  note: '5 IAM roles, cross-app 403/404 uniform isolation, spoof 422 reject, offline KMS P-256 verify.',
                },
                {
                  label: 'Historical & Library Replays',
                  value: '8/8 + 3/3',
                  note: 'BugsInPy across 5 projects (Compiler 1.1/1.2) plus more-itertools, boltons, and num2words pairs.',
                },
                {
                  label: 'Codec Benchmark (10k iters)',
                  value: '44.02 → 7.67 µs',
                  note: 'json_v1 (140 B) vs binary_128b (128 B). Note: in-process p95 still missed G8 targets.',
                },
              ].map((stat) => (
                <div
                  key={stat.label}
                  style={{
                    background: 'var(--bg-surface-elevated)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: 12,
                    padding: 24,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                  }}
                >
                  <span className="meta-upper" style={{ color: '#8C92A4' }}>
                    {stat.label}
                  </span>
                  <div style={{ fontSize: 30, fontWeight: 700, letterSpacing: '-0.025em', color: '#FFFFFF' }}>
                    {stat.value}
                  </div>
                  <p className="body-dark" style={{ fontSize: 13.5 }}>
                    {stat.note}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Hard Surface Switch to Crisp #FFFFFF Light Catalog */}
        <section id="gates-table" className="section-light">
          <div className="container" style={{ display: 'flex', flexDirection: 'column', gap: 64 }}>
            {/* Milestone Gates */}
            <div>
              <div style={{ marginBottom: 24 }}>
                <p className="eyebrow eyebrow-light">Milestone Gates</p>
                <h2 className="h2-section" style={{ marginBottom: 10 }}>
                  Current qualification status
                </h2>
                <p className="body-light" style={{ maxWidth: 640 }}>
                  Statuses reflect checked-in repository evidence only. Open items remain blocked
                  pending hardware, real policy sign-off, or log archival.
                </p>
              </div>
              <div style={{ overflowX: 'auto', border: '1px solid var(--border-light-subtle)', borderRadius: 12 }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: 14 }}>
                  <thead style={{ background: 'var(--bg-light-subtle)' }}>
                    <tr>
                      <th style={{ padding: '14px 16px' }}>Gate</th>
                      <th style={{ padding: '14px 16px' }}>Scope</th>
                      <th style={{ padding: '14px 16px' }}>Status</th>
                      <th style={{ padding: '14px 16px' }}>Observed Evidence</th>
                      <th style={{ padding: '14px 16px' }}>Report</th>
                    </tr>
                  </thead>
                  <tbody>
                    {GATE_ROWS.map((g) => (
                      <tr key={g.id} style={{ borderTop: '1px solid var(--border-light-subtle)' }}>
                        <td style={{ padding: '14px 16px', fontFamily: 'var(--font-mono)', fontWeight: 700, whiteSpace: 'nowrap' }}>
                          {g.id}
                        </td>
                        <td style={{ padding: '14px 16px', fontWeight: 600 }}>{g.scope}</td>
                        <td style={{ padding: '14px 16px', whiteSpace: 'nowrap' }}>
                          <span className={badgeClass(g.status)}>{g.status}</span>
                        </td>
                        <td style={{ padding: '14px 16px', color: 'var(--text-on-light-body)' }}>{g.summary}</td>
                        <td style={{ padding: '14px 16px', whiteSpace: 'nowrap' }}>
                          <Link to={`/docs/${g.evidenceSlug}`} className="link-arrow link-arrow-light">
                            Read <span className="arrow-shift">→</span>
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* 5 IAM API Routes */}
            <div id="api">
              <div style={{ marginBottom: 24 }}>
                <p className="eyebrow eyebrow-light">Control Plane Contract</p>
                <h2 className="h2-section" style={{ marginBottom: 10 }}>
                  5 AWS_IAM API routes
                </h2>
                <p className="body-light" style={{ maxWidth: 640 }}>
                  Defined in root <code>template.yaml</code> and implemented by{' '}
                  <code>cloud/ingest/app.py</code> and <code>cloud/query/app.py</code>.
                </p>
              </div>
              <div style={{ overflowX: 'auto', border: '1px solid var(--border-light-subtle)', borderRadius: 12 }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: 13.5 }}>
                  <thead style={{ background: 'var(--bg-light-subtle)' }}>
                    <tr>
                      <th style={{ padding: '12px 16px' }}>Method</th>
                      <th style={{ padding: '12px 16px' }}>Route</th>
                      <th style={{ padding: '12px 16px' }}>Auth / Role</th>
                      <th style={{ padding: '12px 16px' }}>Handler</th>
                      <th style={{ padding: '12px 16px' }}>Contract Guarantee</th>
                    </tr>
                  </thead>
                  <tbody>
                    {API_ROUTES.map((r) => (
                      <tr key={r.method + r.path} style={{ borderTop: '1px solid var(--border-light-subtle)' }}>
                        <td style={{ padding: '12px 16px', fontFamily: 'var(--font-mono)', fontWeight: 700, color: r.method === 'POST' ? '#1060FF' : '#009C6E' }}>
                          {r.method}
                        </td>
                        <td style={{ padding: '12px 16px', fontFamily: 'var(--font-mono)', whiteSpace: 'nowrap' }}>
                          {r.path}
                        </td>
                        <td style={{ padding: '12px 16px', whiteSpace: 'nowrap' }}>{r.auth}</td>
                        <td style={{ padding: '12px 16px', fontFamily: 'var(--font-mono)' }}>{r.lambda}</td>
                        <td style={{ padding: '12px 16px', color: 'var(--text-on-light-body)' }}>{r.contract}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* CLI Reference */}
            <div id="cli">
              <div style={{ marginBottom: 24 }}>
                <p className="eyebrow eyebrow-light">Local Operator Commands</p>
                <h2 className="h2-section" style={{ marginBottom: 10 }}>
                  CLI &amp; demo reference
                </h2>
                <p className="body-light" style={{ maxWidth: 640 }}>
                  Copyable commands for local setup, capture checks, blind accuracy evaluation, and
                  restricted replay.
                </p>
              </div>
              <div style={{ overflowX: 'auto', border: '1px solid var(--border-light-subtle)', borderRadius: 12 }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: 13.5 }}>
                  <thead style={{ background: 'var(--bg-light-subtle)' }}>
                    <tr>
                      <th style={{ padding: '12px 16px' }}>Command</th>
                      <th style={{ padding: '12px 16px' }}>Purpose</th>
                      <th style={{ padding: '12px 16px' }}>Exit / Output</th>
                      <th style={{ padding: '12px 16px' }}>Copy</th>
                    </tr>
                  </thead>
                  <tbody>
                    {CLI_COMMANDS.map((c) => (
                      <tr key={c.command} style={{ borderTop: '1px solid var(--border-light-subtle)' }}>
                        <td style={{ padding: '12px 16px', fontFamily: 'var(--font-mono)', fontSize: 12.5 }}>
                          {c.command}
                        </td>
                        <td style={{ padding: '12px 16px', color: 'var(--text-on-light-body)' }}>{c.purpose}</td>
                        <td style={{ padding: '12px 16px', color: 'var(--text-on-light-muted)', whiteSpace: 'nowrap' }}>
                          {c.exitNote}
                        </td>
                        <td style={{ padding: '12px 16px', whiteSpace: 'nowrap' }}>
                          <button
                            type="button"
                            className="btn btn-outline-light btn-sm"
                            onClick={() => copy(c.command)}
                          >
                            {copiedCmd === c.command ? (
                              <>
                                <Check size={13} color="#009C6E" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy size={13} /> Copy
                              </>
                            )}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
};
