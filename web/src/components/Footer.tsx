import React from 'react';
import { Link } from 'react-router-dom';
import { Globe, Monitor, Moon, Sun } from 'lucide-react';
import { BrandLockup } from './Brand';
import { BTM_MODULES } from '../data/btmData';

export const Footer: React.FC = () => (
  <footer className="footer-dark">
    <div className="container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 24, marginBottom: 40 }}>
        <div className="footer-grid" style={{ width: '100%' }}>
          <div>
            <Link to="/">
              <BrandLockup tone="dark" />
            </Link>
            <p className="body-dark" style={{ fontSize: 13.5, marginTop: 14, maxWidth: 260 }}>
              Static documentation, architecture, and evidence portal. Bug Time Machine itself runs locally on Linux amd64 with optional AWS control-plane deployment.
            </p>
            <div style={{ marginTop: 18 }}>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 6,
                  border: '1px solid rgba(255,255,255,0.2)',
                  borderRadius: 9999,
                  padding: '6px 12px',
                  fontSize: 12.5,
                  color: '#D1D5E0',
                }}
              >
                <Globe size={14} /> Target: linux/amd64
              </span>
            </div>
          </div>

          <div>
            <h4 className="footer-col-title">Modules</h4>
            <ul className="footer-list">
              {BTM_MODULES.map((m) => (
                <li key={m.key}>
                  <Link to={`/docs/${m.docSlug}`}>{m.name}</Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h4 className="footer-col-title">Evidence</h4>
            <ul className="footer-list">
              <li><Link to="/library">All Specs & Reports</Link></li>
              <li><Link to="/docs/docs-evidence-accuracy-review">Compiler 1.2 Accuracy</Link></li>
              <li><Link to="/docs/docs-evidence-local-submission">Local Submission</Link></li>
              <li><Link to="/docs/docs-evidence-m3-multirole-authz-2026-12-20">AWS Authz (28/28)</Link></li>
              <li><Link to="/docs/docs-evidence-bugsinpy-pilot-2026-12-20">BugsInPy 8-Case Pilot</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="footer-col-title">Developers</h4>
            <ul className="footer-list">
              <li><Link to="/docs">Developer Portal</Link></li>
              <li><Link to="/docs/submission">Reviewer Guide</Link></li>
              <li><Link to="/docs/docs-build-and-test">Build & Test Matrix</Link></li>
              <li><Link to="/gates#cli">CLI Reference</Link></li>
              <li><Link to="/gates#api">5 IAM API Routes</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="footer-col-title">Project</h4>
            <ul className="footer-list">
              <li><Link to="/about">About & Non-Goals</Link></li>
              <li><Link to="/gates">Milestone Gates</Link></li>
              <li><Link to="/docs/docs-limitations">ADR-043 Decisions</Link></li>
              <li><Link to="/docs/docs-aws-operations">AWS Hosting Notes</Link></li>
              <li>
                <a href="https://github.com/chauhanaman41/Bug-Time-Machine-repository" target="_blank" rel="noreferrer">
                  GitHub Repo <span className="arrow-ext">↗</span>
                </a>
              </li>
            </ul>
          </div>
        </div>
      </div>

      <div
        style={{
          borderTop: '1px solid rgba(255,255,255,0.08)',
          paddingTop: 22,
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 14,
          fontSize: 12,
          color: 'var(--text-on-dark-muted)',
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 18 }}>
          <span>Bug Time Machine · Local-first prototype (main / 24c0784+)</span>
          <span>No cookies · No telemetry · Static documentation build</span>
        </div>
        <span>S3 + CloudFront ready</span>
      </div>
    </div>
  </footer>
);

export const DevFooter: React.FC<{
  mode: 'system' | 'dark' | 'light';
  onChangeMode: (m: 'system' | 'dark' | 'light') => void;
}> = ({ mode, onChangeMode }) => (
  <footer style={{ borderTop: '1px solid var(--dev-border)', padding: '24px 0', marginTop: 48 }}>
    <div
      className="container"
      style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}
    >
      <span style={{ fontSize: 12.5, color: 'var(--dev-text-muted)' }}>
        Bug Time Machine Developer Portal · Read-only snapshot of repository specifications & evidence
      </span>
      <div
        role="group"
        aria-label="Theme switcher"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          border: '1px solid var(--dev-border)',
          borderRadius: 9999,
          padding: 3,
          gap: 2,
          background: 'var(--dev-surface)',
        }}
      >
        {([
          ['system', Monitor, 'System'],
          ['dark', Moon, 'Dark'],
          ['light', Sun, 'Light'],
        ] as const).map(([key, Icon, lbl]) => (
          <button
            key={key}
            type="button"
            onClick={() => onChangeMode(key)}
            aria-pressed={mode === key}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              border: 'none',
              borderRadius: 9999,
              padding: '4px 10px',
              fontSize: 12,
              cursor: 'pointer',
              background: mode === key ? 'var(--accent-blue-primary)' : 'transparent',
              color: mode === key ? '#FFFFFF' : 'var(--dev-text-muted)',
            }}
          >
            <Icon size={12} /> {lbl}
          </button>
        ))}
      </div>
    </div>
  </footer>
);
