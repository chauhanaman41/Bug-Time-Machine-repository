import React from 'react';
import { Link } from 'react-router-dom';
import { Cloud, HardDrive, ShieldAlert } from 'lucide-react';
import { Footer } from '../components/Footer';
import { Navbar } from '../components/Navbar';
import { HeroBeams } from '../components/Visuals';

export const AboutPage: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => (
  <div style={{ minHeight: '100vh', background: 'var(--bg-canvas-primary)' }}>
    <Navbar onOpenSearch={onOpenSearch} />

    <main>
      {/* Editorial Dark Hero */}
      <section className="hero-section" style={{ minHeight: 420, padding: '72px 0' }}>
        <HeroBeams />
        <div className="container" style={{ position: 'relative', zIndex: 2 }}>
          <div style={{ maxWidth: 740, display: 'flex', flexDirection: 'column', gap: 18 }}>
            <p className="eyebrow">About Bug Time Machine</p>
            <h1 className="h1-hero" style={{ fontSize: 'clamp(36px, 4.8vw, 58px)' }}>
              Built for honest, privacy-bounded reproduction
            </h1>
            <p className="body-dark" style={{ fontSize: 17 }}>
              Bug Time Machine records only pre-approved structural facts about failing software
              requests, reconstructs fresh synthetic failing inputs without inspecting original user
              payloads, and verifies reproduction inside isolated Linux containers.
            </p>
            <p className="body-dark">
              This web frontend is strictly a static documentation, architecture, and evidence
              portal. It does not execute the flight recorder, Docker sandbox, or AWS API in your
              browser.
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 8 }}>
              <Link to="/docs/submission" className="btn btn-white btn-lg">
                Local quickstart <span className="arrow-shift">→</span>
              </Link>
              <Link to="/library" className="btn btn-outline-dark btn-lg">
                Browse all docs
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Light Editorial Breakdown */}
      <section className="section-light">
        <div className="container">
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
              gap: 24,
              marginBottom: 56,
            }}
          >
            {[
              {
                icon: HardDrive,
                title: 'Local-first runtime',
                body: 'Python 3.12 + uv, SO_PASSCRED Unix datagrams, SQLite durable spool, and Docker cgroup v2 H3 workers run on Linux amd64 (or WSL2 Ubuntu for local testing).',
              },
              {
                icon: ShieldAlert,
                title: 'Explicit non-goals',
                body: 'Not a full-body APM tracer, not zero-information disclosure (buckets & exception codes remain visible), and never runs arbitrary commands from capsules.',
              },
              {
                icon: Cloud,
                title: 'AWS hosting readiness',
                body: 'Static assets build to web/dist/ with a parameterized CloudFormation template under web/aws-hosting/ (private SSE-S3 + CloudFront OAC + SPA rewrite). Not yet deployed.',
              },
            ].map(({ icon: Icon, title, body }) => (
              <div
                key={title}
                style={{
                  border: '1px solid var(--border-light-subtle)',
                  borderRadius: 12,
                  padding: 24,
                  background: '#FFFFFF',
                }}
              >
                <div
                  style={{
                    width: 40,
                    height: 40,
                    borderRadius: 10,
                    background: 'var(--bg-light-subtle)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    marginBottom: 14,
                  }}
                >
                  <Icon size={20} color="#1060FF" />
                </div>
                <h2 style={{ fontSize: 18, margin: '0 0 8px' }}>{title}</h2>
                <p className="body-light" style={{ fontSize: 14.5 }}>
                  {body}
                </p>
              </div>
            ))}
          </div>

          <div
            style={{
              border: '1px solid var(--border-light-subtle)',
              borderRadius: 12,
              padding: 32,
              background: 'var(--bg-light-subtle)',
            }}
          >
            <p className="eyebrow eyebrow-light">Current Limitations Snapshot</p>
            <h2 className="h3-feature" style={{ marginBottom: 14 }}>
              What remains open before production claims
            </h2>
            <ul
              style={{
                margin: 0,
                paddingLeft: 20,
                display: 'flex',
                flexDirection: 'column',
                gap: 8,
                color: 'var(--text-on-light-body)',
                fontSize: 14.5,
                lineHeight: 1.55,
              }}
            >
              <li>
                <strong>G8 performance qualification:</strong> In-process ASGI latency pilots
                missed p95 budgets; dedicated bare-metal Ubuntu 24.04 + external load generator are
                still required.
              </li>
              <li>
                <strong>M4 real-application approval:</strong> Draft BugsInPy policies/SRPDs remain
                isolated outside trusted directories pending privacy/legal sign-off.
              </li>
              <li>
                <strong>G6 cross-host log archival:</strong> Independent EC2 replay was reported
                passing, but the raw remote output file is not yet archived in the repository.
              </li>
              <li>
                <strong>Docs static hosting:</strong> AWS S3 + CloudFront deployment is prepared in{' '}
                <code>web/aws-hosting/template.yaml</code> and awaits your AWS profile, region, and
                optional custom domain.
              </li>
            </ul>
            <div style={{ marginTop: 20 }}>
              <Link to="/docs/docs-limitations" className="link-arrow link-arrow-light">
                Read full ADR-043 &amp; risk register <span className="arrow-shift">→</span>
              </Link>
            </div>
          </div>
        </div>
      </section>
    </main>

    <Footer />
  </div>
);
