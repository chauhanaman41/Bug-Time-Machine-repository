import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BookOpen,
  ChevronDown,
  FileCheck2,
  FlaskConical,
  GitBranch,
  Layers,
  Lock,
  Menu,
  Scale,
  Search,
  ShieldCheck,
  Terminal,
  X,
} from 'lucide-react';
import { BrandLockup, ModuleIcon } from './Brand';
import { BTM_MODULES } from '../data/btmData';

type MenuKey = 'solutions' | 'modules' | 'docs' | 'evidence' | null;

export const Navbar: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => {
  const [openMenu, setOpenMenu] = useState<MenuKey>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpenMenu(null);
        setMobileOpen(false);
      }
    };
    const onClick = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('mousedown', onClick);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('mousedown', onClick);
    };
  }, []);

  const toggle = (k: Exclude<MenuKey, null>) => setOpenMenu((cur) => (cur === k ? null : k));
  const close = () => {
    setOpenMenu(null);
    setMobileOpen(false);
  };

  const captureMods = BTM_MODULES.filter((m) => m.pillar === 'capture');
  const replayMods = BTM_MODULES.filter((m) => m.pillar === 'replay');

  return (
    <header className="mkt-nav-wrap" ref={wrapRef}>
      <div className="mkt-nav-inner">
        <div className="mkt-nav-left">
          <Link to="/" onClick={close} aria-label="Bug Time Machine Home">
            <BrandLockup tone="light" />
          </Link>

          <nav className="mkt-nav-links" aria-label="Primary">
            {/* 1. Rich Feature Stack (Solutions) */}
            <div className="mega-anchor">
              <button
                type="button"
                className="nav-trigger"
                aria-expanded={openMenu === 'solutions'}
                onClick={() => toggle('solutions')}
              >
                Workflow <ChevronDown size={14} strokeWidth={1.7} />
              </button>
              {openMenu === 'solutions' && (
                <div className="mega-panel" style={{ width: 400 }}>
                  <Link className="mega-row" to="/docs/docs-recorder-08-flight-recorder-spec" onClick={close}>
                    <ShieldCheck size={20} strokeWidth={1.5} color="#4B505D" />
                    <div>
                      <div className="mega-row-title">Capture without raw payloads</div>
                      <div className="mega-row-desc">Pure ASGI hooks, SO_PASSCRED Unix datagrams, and four-gate privacy filtering.</div>
                    </div>
                  </Link>
                  <Link className="mega-row" to="/docs/docs-evidence-accuracy-review" onClick={close}>
                    <FlaskConical size={20} strokeWidth={1.5} color="#4B505D" />
                    <div>
                      <div className="mega-row-title">Blind synthetic reconstruction</div>
                      <div className="mega-row-desc">Compiler 1.2 intersects schema bounds with approved buckets inside BudgetLedger.</div>
                    </div>
                  </Link>
                  <Link className="mega-row" to="/docs/docs-reproduction-15-replay-engine-spec" onClick={close}>
                    <Lock size={20} strokeWidth={1.5} color="#4B505D" />
                    <div>
                      <div className="mega-row-title">Isolated 5/5 Docker verification</div>
                      <div className="mega-row-desc">Digest-pinned linux/amd64 workers with --network none, read-only rootfs, and fixed controls.</div>
                    </div>
                  </Link>
                  <hr className="mega-divider" />
                  <Link
                    to="/docs/submission"
                    onClick={close}
                    style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13.5, fontWeight: 600, color: '#1060FF', padding: '4px 12px' }}
                  >
                    <span>Run the connected local demo</span>
                    <span className="arrow-shift">→</span>
                  </Link>
                </div>
              )}
            </div>

            {/* 2. Categorized Product Directory (Modules) */}
            <div className="mega-anchor">
              <button
                type="button"
                className="nav-trigger"
                aria-expanded={openMenu === 'modules'}
                onClick={() => toggle('modules')}
              >
                Modules <ChevronDown size={14} strokeWidth={1.7} />
              </button>
              {openMenu === 'modules' && (
                <div className="mega-panel" style={{ width: 560 }}>
                  <div style={{ marginBottom: 14 }}>
                    <div style={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#6E7485', marginBottom: 6 }}>
                      Pillar 1 · Local Capture & Privacy
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
                      {captureMods.map((m) => (
                        <Link key={m.key} className="mega-row" to={`/docs/${m.docSlug}`} onClick={close}>
                          <ModuleIcon module={m.key} size={20} />
                          <div>
                            <div className="mega-row-title">{m.name}</div>
                            <div className="mega-row-desc">{m.shortTag} · {m.specRef}</div>
                          </div>
                        </Link>
                      ))}
                    </div>
                  </div>
                  <hr className="mega-divider" />
                  <div>
                    <div style={{ fontSize: 12, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: '#6E7485', marginBottom: 6 }}>
                      Pillar 2 · Replay & Control Plane
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
                      {replayMods.map((m) => (
                        <Link key={m.key} className="mega-row" to={`/docs/${m.docSlug}`} onClick={close}>
                          <ModuleIcon module={m.key} size={20} />
                          <div>
                            <div className="mega-row-title">{m.name}</div>
                            <div className="mega-row-desc">{m.shortTag} · {m.specRef}</div>
                          </div>
                        </Link>
                      ))}
                    </div>
                  </div>
                  <hr className="mega-divider" />
                  <Link
                    to="/gates"
                    onClick={close}
                    style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13.5, fontWeight: 600, color: '#1060FF', padding: '2px 12px' }}
                  >
                    <span>View milestone gates, CLI & 5 IAM API routes</span>
                    <span className="arrow-shift">→</span>
                  </Link>
                </div>
              )}
            </div>

            {/* 3. Compact Icon List (Docs) */}
            <div className="mega-anchor">
              <button
                type="button"
                className="nav-trigger"
                aria-expanded={openMenu === 'docs'}
                onClick={() => toggle('docs')}
              >
                Docs <ChevronDown size={14} strokeWidth={1.7} />
              </button>
              {openMenu === 'docs' && (
                <div className="mega-panel" style={{ width: 256 }}>
                  <Link className="mega-row" to="/docs" onClick={close}>
                    <BookOpen size={18} strokeWidth={1.5} color="#4B505D" />
                    <span className="mega-row-title">Developer Portal</span>
                  </Link>
                  <Link className="mega-row" to="/docs/submission" onClick={close}>
                    <Terminal size={18} strokeWidth={1.5} color="#4B505D" />
                    <span className="mega-row-title">Reviewer Guide</span>
                  </Link>
                  <Link className="mega-row" to="/docs/docs-build-and-test" onClick={close}>
                    <Layers size={18} strokeWidth={1.5} color="#4B505D" />
                    <span className="mega-row-title">Build & Test Matrix</span>
                  </Link>
                  <Link className="mega-row" to="/docs/docs-limitations" onClick={close}>
                    <Scale size={18} strokeWidth={1.5} color="#4B505D" />
                    <span className="mega-row-title">ADR-043 Decisions</span>
                  </Link>
                </div>
              )}
            </div>

            {/* 4. Dual-Column Directory (Evidence) */}
            <div className="mega-anchor">
              <button
                type="button"
                className="nav-trigger"
                aria-expanded={openMenu === 'evidence'}
                onClick={() => toggle('evidence')}
              >
                Evidence <ChevronDown size={14} strokeWidth={1.7} />
              </button>
              {openMenu === 'evidence' && (
                <div className="mega-panel" style={{ width: 460 }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
                    <Link className="mega-row" to="/library" onClick={close}>
                      <FileCheck2 size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">All Specs & Evidence</span>
                    </Link>
                    <Link className="mega-row" to="/docs/docs-evidence-accuracy-review" onClick={close}>
                      <FlaskConical size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">Accuracy Review</span>
                    </Link>
                    <Link className="mega-row" to="/docs/docs-evidence-m3-multirole-authz-2026-12-20" onClick={close}>
                      <ShieldCheck size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">AWS Authz (28/28)</span>
                    </Link>
                    <Link className="mega-row" to="/docs/docs-evidence-bugsinpy-pilot-2026-12-20" onClick={close}>
                      <GitBranch size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">BugsInPy 8-Case Pilot</span>
                    </Link>
                    <Link className="mega-row" to="/gates" onClick={close}>
                      <Scale size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">Gate Status Matrix</span>
                    </Link>
                    <Link className="mega-row" to="/about" onClick={close}>
                      <BookOpen size={18} strokeWidth={1.5} color="#4B505D" />
                      <span className="mega-row-title">About & Non-Goals</span>
                    </Link>
                  </div>
                </div>
              )}
            </div>

            <Link to="/library" className="nav-trigger" onClick={close}>
              Library
            </Link>
          </nav>
        </div>

        <div className="mkt-nav-right">
          <button
            type="button"
            className="btn btn-ghost-light"
            onClick={onOpenSearch}
            aria-label="Search docs (Ctrl+K)"
          >
            <Search size={16} strokeWidth={1.7} />
            <span>Search</span>
            <span className="keycap" style={{ background: '#F4F5F7', color: '#4B505D', borderColor: '#D5D8E0' }}>⌘K</span>
          </button>
          <a
            href="https://github.com/chauhanaman41/Bug-Time-Machine-repository"
            target="_blank"
            rel="noreferrer"
            className="btn btn-outline-light"
          >
            GitHub <span className="arrow-ext">↗</span>
          </a>
          <Link to="/docs/submission" className="btn btn-primary" onClick={close}>
            Local demo
          </Link>
        </div>

        <button
          type="button"
          className="mobile-menu-btn"
          aria-label="Toggle navigation"
          onClick={() => setMobileOpen((v) => !v)}
        >
          {mobileOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </div>

      {mobileOpen && (
        <div className="mobile-drawer">
          <Link to="/docs" className="mega-row" onClick={close}><span className="mega-row-title">Developer Docs</span></Link>
          <Link to="/library" className="mega-row" onClick={close}><span className="mega-row-title">Spec & Evidence Library</span></Link>
          <Link to="/gates" className="mega-row" onClick={close}><span className="mega-row-title">Gates, CLI & API Reference</span></Link>
          <Link to="/about" className="mega-row" onClick={close}><span className="mega-row-title">About & Non-Goals</span></Link>
          <hr className="mega-divider" />
          <div style={{ display: 'flex', gap: 10 }}>
            <button type="button" className="btn btn-outline-light" style={{ flex: 1 }} onClick={() => { close(); onOpenSearch(); }}>
              <Search size={15} /> Search
            </button>
            <Link to="/docs/submission" className="btn btn-primary" style={{ flex: 1 }} onClick={close}>
              Local demo
            </Link>
          </div>
        </div>
      )}
    </header>
  );
};
