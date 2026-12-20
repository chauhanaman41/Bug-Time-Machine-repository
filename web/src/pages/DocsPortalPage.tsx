import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  FileCode2,
  GitBranch,
  Layers,
  ShieldCheck,
} from 'lucide-react';
import docsIndex from '../data/docs-index.json';
import { BTM_MODULES, DEV_SHORTCUT_PILLS, GATE_ROWS } from '../data/btmData';
import { ModuleIcon, type ModuleKey } from '../components/Brand';
import { DevNavbar } from '../components/DevNavbar';
import { DevFooter } from '../components/Footer';
import { DevWireframe } from '../components/Visuals';

interface DocRecord {
  slug: string;
  docNumber: string | null;
  path: string;
  title: string;
  type: string;
  status: string;
  modules: string[];
  surface: string;
  dateIso: string;
  dateLabel: string;
  excerpt: string;
  headings: { level: number; text: string; id: string }[];
  verifiedOnly: boolean;
  wordCount: number;
  format: string;
}

interface DocContentPayload {
  slug: string;
  path: string;
  title: string;
  content: string;
}

const ALL_DOCS = docsIndex.docs as DocRecord[];

function slugifyHeading(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function getNodeText(node: React.ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(getNodeText).join('');
  if (React.isValidElement(node)) return getNodeText(node.props.children);
  return '';
}

export const DocsPortalPage: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => {
  const { slug } = useParams<{ slug?: string }>();
  const navigate = useNavigate();

  const [themeMode, setThemeMode] = useState<'system' | 'dark' | 'light'>(() => {
    const saved = window.localStorage.getItem('btm-dev-theme');
    return saved === 'light' || saved === 'dark' || saved === 'system' ? saved : 'dark';
  });
  const [resolvedTheme, setResolvedTheme] = useState<'dark' | 'light'>('dark');
  const [activeMod, setActiveMod] = useState<ModuleKey | 'all'>('all');
  const [docBody, setDocBody] = useState<DocContentPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    window.localStorage.setItem('btm-dev-theme', themeMode);
    if (themeMode !== 'system') {
      setResolvedTheme(themeMode);
      return;
    }
    const mq = window.matchMedia?.('(prefers-color-scheme: light)');
    const apply = () => setResolvedTheme(mq?.matches ? 'light' : 'dark');
    apply();
    mq?.addEventListener?.('change', apply);
    return () => mq?.removeEventListener?.('change', apply);
  }, [themeMode]);

  const activeDoc = useMemo(
    () => (slug ? ALL_DOCS.find((d) => d.slug === slug) ?? null : null),
    [slug],
  );

  useEffect(() => {
    if (!slug) {
      setDocBody(null);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetch(`/doc-content/${slug}.json`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<DocContentPayload>;
      })
      .then((data) => {
        if (!cancelled) {
          setDocBody(data);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDocBody(null);
          setError('Document payload not found in static snapshot.');
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [slug]);

  const filteredDocs = useMemo(() => {
    if (activeMod === 'all') return ALL_DOCS;
    return ALL_DOCS.filter((d) => d.modules.includes(activeMod));
  }, [activeMod]);

  const docIndex = activeDoc ? ALL_DOCS.findIndex((d) => d.slug === activeDoc.slug) : -1;
  const prevDoc = docIndex > 0 ? ALL_DOCS[docIndex - 1] : null;
  const nextDoc = docIndex >= 0 && docIndex < ALL_DOCS.length - 1 ? ALL_DOCS[docIndex + 1] : null;

  return (
    <div
      data-dev-theme={resolvedTheme}
      style={{
        background: 'var(--dev-bg)',
        color: 'var(--dev-text)',
        minHeight: '100vh',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <DevNavbar onOpenSearch={onOpenSearch} theme={resolvedTheme} />

      <main style={{ flex: 1 }}>
        {!slug ? (
          <>
            {/* Technical Hero with curved neon wireframe */}
            <section
              style={{
                position: 'relative',
                overflow: 'hidden',
                borderBottom: '1px solid var(--dev-border)',
                padding: '64px 0 56px',
              }}
            >
              <DevWireframe />
              <div className="container" style={{ position: 'relative', zIndex: 1 }}>
                <p
                  style={{
                    fontFamily: 'var(--font-mono)',
                    fontSize: 12,
                    color: 'var(--dev-text-muted)',
                    letterSpacing: '0.08em',
                    textTransform: 'uppercase',
                    margin: '0 0 14px',
                  }}
                >
                  {ALL_DOCS.length} indexed Markdown specs, plans &amp; evidence records
                </p>
                <h1 className="h1-hero" style={{ maxWidth: 820 }}>
                  <span
                    style={{
                      background: 'var(--grad-dev-headline)',
                      WebkitBackgroundClip: 'text',
                      backgroundClip: 'text',
                      color: 'transparent',
                    }}
                  >
                    Build, verify &amp; audit
                  </span>
                  <br />
                  <span style={{ color: 'var(--dev-text)' }}>Bug Time Machine</span>
                </h1>
                <p
                  style={{
                    fontSize: 18,
                    color: 'var(--dev-text-secondary)',
                    maxWidth: 640,
                    lineHeight: 1.55,
                    margin: '18px 0 0',
                  }}
                >
                  Read the exact numbered specifications, Draft 2020-12 contract guides, CLI
                  references, and sanitized replay evidence directly in-browser.
                </p>
              </div>
            </section>

            {/* Module Quick-Filter Pill Strip */}
            <section style={{ padding: '36px 0 24px' }}>
              <div className="container">
                <p
                  style={{
                    fontSize: 13,
                    fontWeight: 600,
                    color: 'var(--dev-text-muted)',
                    margin: '0 0 14px',
                  }}
                >
                  Explore specifications &amp; evidence by module
                </p>
                <div className="pill-filter-row">
                  <button
                    type="button"
                    className={`module-pill-btn ${activeMod === 'all' ? 'active' : ''}`}
                    onClick={() => setActiveMod('all')}
                  >
                    <Layers size={16} /> All ({ALL_DOCS.length})
                  </button>
                  {BTM_MODULES.map((m) => (
                    <button
                      key={m.key}
                      type="button"
                      className={`module-pill-btn ${activeMod === m.key ? 'active' : ''}`}
                      onClick={() => setActiveMod((cur) => (cur === m.key ? 'all' : m.key))}
                    >
                      <ModuleIcon module={m.key} size={16} />
                      <span>{m.name}</span>
                    </button>
                  ))}
                </div>
              </div>
            </section>

            {/* 3×2 Asymmetric Bento Showcase Grid */}
            <section style={{ padding: '20px 0 48px' }}>
              <div className="container">
                <div className="dev-bento">
                  {/* Card 1: Tall 1×2 stacked gate status cards */}
                  <Link to="/gates" className="bento-card bento-tall">
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                      {GATE_ROWS.slice(0, 4).map((g, idx) => (
                        <div
                          key={g.id}
                          style={{
                            background: 'var(--dev-surface)',
                            border: '1px solid var(--dev-border)',
                            borderRadius: 10,
                            padding: '12px 14px',
                            transform: `rotate(${idx % 2 === 0 ? -1.4 : 1.1}deg) translateX(${idx * 4}px)`,
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <strong style={{ fontSize: 13 }}>{g.id}</strong>
                            <span
                              style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: 10.5,
                                color:
                                  g.status === 'PASS' || g.status === 'VERIFIED & TORN DOWN'
                                    ? '#00CA8E'
                                    : g.status === 'PARTIAL' || g.status === 'USER-REPORTED'
                                      ? '#FFCF25'
                                      : '#F24C53',
                              }}
                            >
                              {g.status}
                            </span>
                          </div>
                          <div style={{ fontSize: 12, color: 'var(--dev-text-muted)', marginTop: 4 }}>
                            {g.scope}
                          </div>
                        </div>
                      ))}
                    </div>
                    <div>
                      <h2 className="h4-card" style={{ marginBottom: 8 }}>
                        Qualification gates &amp; status
                      </h2>
                      <p style={{ fontSize: 14, color: 'var(--dev-text-secondary)', margin: '0 0 12px', lineHeight: 1.55 }}>
                        Inspect every H0–H6, G6, G8, and M0–M4 gate honestly—including open
                        performance work and draft policy status.
                      </p>
                      <span className="link-arrow" style={{ color: 'var(--dev-link)' }}>
                        Open gate matrix <span className="arrow-shift">→</span>
                      </span>
                    </div>
                  </Link>

                  {/* Card 2: Wide 2×1 Search with ease */}
                  <div className="bento-card bento-wide">
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        gap: 20,
                        flexWrap: 'wrap',
                      }}
                    >
                      <div style={{ maxWidth: 420 }}>
                        <h2 className="h4-card" style={{ marginBottom: 8 }}>
                          Search with ease
                        </h2>
                        <p style={{ fontSize: 14, color: 'var(--dev-text-secondary)', margin: 0, lineHeight: 1.55 }}>
                          Jump straight to any numbered specification, CLI flag, qualification gate,
                          or evidence report with the keyboard command palette.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={onOpenSearch}
                        style={{
                          display: 'inline-flex',
                          gap: 10,
                          background: 'transparent',
                          border: 'none',
                          cursor: 'pointer',
                          padding: 0,
                        }}
                        aria-label="Open command palette"
                      >
                        {['⌘', 'K'].map((k) => (
                          <span
                            key={k}
                            style={{
                              width: 64,
                              height: 64,
                              borderRadius: 14,
                              background: 'linear-gradient(145deg, #252834, #141519)',
                              border: '1px solid rgba(255,255,255,0.18)',
                              boxShadow: '0 10px 24px rgba(0,0,0,0.45)',
                              color: '#FFFFFF',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                              fontFamily: 'var(--font-mono)',
                              fontSize: 26,
                              fontWeight: 600,
                            }}
                          >
                            {k}
                          </span>
                        ))}
                      </button>
                    </div>

                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 8 }}>
                      {DEV_SHORTCUT_PILLS.map((p, i) => (
                        <Link
                          key={p.slug}
                          to={`/docs/${p.slug}`}
                          style={{
                            border: '1px solid var(--dev-border)',
                            borderBottom:
                              i === 2
                                ? '2px solid var(--dev-link)'
                                : '1px solid var(--dev-border)',
                            borderRadius: 8,
                            padding: '8px 12px',
                            fontSize: 12.5,
                            color: 'var(--dev-text)',
                            background: 'var(--dev-surface)',
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 6,
                          }}
                        >
                          <span>{p.label}</span>
                          <span style={{ color: 'var(--dev-link)' }}>→</span>
                        </Link>
                      ))}
                    </div>
                  </div>

                  {/* Card 3: Module icon dock */}
                  <Link to="/library" className="bento-card">
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                      {BTM_MODULES.map((m) => (
                        <span
                          key={m.key}
                          style={{
                            width: 40,
                            height: 40,
                            borderRadius: 10,
                            background: 'var(--dev-surface)',
                            border: '1px solid var(--dev-border)',
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                          }}
                        >
                          <ModuleIcon module={m.key} size={20} />
                        </span>
                      ))}
                    </div>
                    <div>
                      <h2 className="h4-card" style={{ marginBottom: 6 }}>
                        Filterable doc library
                      </h2>
                      <span className="link-arrow" style={{ color: 'var(--dev-link)' }}>
                        Browse catalog <span className="arrow-shift">→</span>
                      </span>
                    </div>
                  </Link>

                  {/* Card 4: Glowing mini architecture flow SVG */}
                  <Link to="/docs/docs-backend-17-aws-backend-spec" className="bento-card">
                    <svg viewBox="0 0 280 84" width="100%" aria-hidden="true">
                      <line x1="36" y1="42" x2="244" y2="42" stroke="#38BDF8" strokeDasharray="4 4" strokeOpacity="0.65" />
                      {[
                        [36, '#7B42BC', 'IPC'],
                        [106, '#F24C53', 'SRPD'],
                        [176, '#00CA8E', 'H3'],
                        [244, '#1563FF', 'KMS'],
                      ].map(([cx, col, lbl]) => (
                        <g key={String(lbl)}>
                          <circle cx={Number(cx)} cy="42" r="18" fill={String(col)} fillOpacity="0.2" stroke={String(col)} />
                          <text x={Number(cx)} y="46" textAnchor="middle" fill={resolvedTheme === 'light' ? '#0C0D10' : '#FFFFFF'} fontSize="9.5" fontFamily="JetBrains Mono, monospace">
                            {lbl}
                          </text>
                        </g>
                      ))}
                    </svg>
                    <div>
                      <h2 className="h4-card" style={{ marginBottom: 6 }}>
                        5-route AWS_IAM plane
                      </h2>
                      <span className="link-arrow" style={{ color: 'var(--dev-link)' }}>
                        Read backend spec <span className="arrow-shift">→</span>
                      </span>
                    </div>
                  </Link>
                </div>
              </div>
            </section>

            {/* Indexed Document List */}
            <section style={{ padding: '24px 0 40px' }}>
              <div className="container">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20, flexWrap: 'wrap', gap: 12 }}>
                  <h2 className="h3-feature">
                    {activeMod === 'all' ? 'All repository documents' : `Filtered: ${activeMod}`}
                  </h2>
                  <span style={{ fontSize: 13, color: 'var(--dev-text-muted)' }}>
                    {filteredDocs.length} documents
                  </span>
                </div>

                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(auto-fill, minmax(290px, 1fr))',
                    gap: 16,
                  }}
                >
                  {filteredDocs.map((doc) => (
                    <Link
                      key={doc.slug}
                      to={`/docs/${doc.slug}`}
                      style={{
                        background: 'var(--dev-card)',
                        border: '1px solid var(--dev-border)',
                        borderRadius: 12,
                        padding: 18,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                        transition: 'border-color 150ms ease, background 150ms ease',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                        <span
                          style={{
                            fontFamily: 'var(--font-mono)',
                            fontSize: 10.5,
                            textTransform: 'uppercase',
                            color: 'var(--dev-text-muted)',
                            letterSpacing: '0.06em',
                          }}
                        >
                          {doc.type} · {doc.surface}
                        </span>
                        <ModuleIcon module={(doc.modules[0] ?? 'recorder') as ModuleKey} size={14} />
                      </div>
                      <strong style={{ fontSize: 15.5, color: 'var(--dev-text)', lineHeight: 1.32 }}>
                        {doc.title}
                      </strong>
                      <span style={{ fontSize: 13, color: 'var(--dev-text-secondary)', lineHeight: 1.48 }}>
                        {doc.excerpt || doc.path}
                      </span>
                      <span
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: 11,
                          color: 'var(--dev-text-muted)',
                          marginTop: 'auto',
                        }}
                      >
                        {doc.path}
                      </span>
                    </Link>
                  ))}
                </div>
              </div>
            </section>

            {/* Support / Next-Step Band */}
            <section style={{ padding: '48px 0 12px', borderTop: '1px solid var(--dev-border)' }}>
              <div className="container">
                <div className="split-50" style={{ alignItems: 'start' }}>
                  <div>
                    <h2 className="h2-section" style={{ marginBottom: 12 }}>
                      Looking for something specific?
                    </h2>
                    <p style={{ fontSize: 15.5, color: 'var(--dev-text-secondary)', lineHeight: 1.6 }}>
                      Use <code>Ctrl/Cmd + K</code> anywhere on the portal, filter documents in the
                      Resource Library, or verify source files directly on GitHub.
                    </p>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                    {[
                      {
                        icon: BookOpen,
                        title: 'Resource Library',
                        desc: 'Faceted light-surface catalog with URL-synced filters.',
                        to: '/library',
                        ext: false,
                      },
                      {
                        icon: ShieldCheck,
                        title: 'Gate Status & API Reference',
                        desc: 'Check H0–H6, G6, G8, M0–M4, CLI flags, and 5 IAM routes.',
                        to: '/gates',
                        ext: false,
                      },
                      {
                        icon: GitBranch,
                        title: 'Source Repository on GitHub',
                        desc: 'Inspect Python 3.12 code, SAM templates, and tests.',
                        to: 'https://github.com/chauhanaman41/Bug-Time-Machine-repository',
                        ext: true,
                      },
                    ].map(({ icon: Icon, title, desc, to, ext }) =>
                      ext ? (
                        <a
                          key={title}
                          href={to}
                          target="_blank"
                          rel="noreferrer"
                          style={{
                            display: 'flex',
                            gap: 14,
                            padding: 14,
                            border: '1px solid var(--dev-border)',
                            borderRadius: 10,
                            background: 'var(--dev-card)',
                          }}
                        >
                          <Icon size={18} color="var(--dev-link)" />
                          <div>
                            <div style={{ fontSize: 14.5, fontWeight: 600 }}>
                              {title} <span className="arrow-ext">↗</span>
                            </div>
                            <div style={{ fontSize: 13, color: 'var(--dev-text-muted)', marginTop: 2 }}>
                              {desc}
                            </div>
                          </div>
                        </a>
                      ) : (
                        <Link
                          key={title}
                          to={to}
                          style={{
                            display: 'flex',
                            gap: 14,
                            padding: 14,
                            border: '1px solid var(--dev-border)',
                            borderRadius: 10,
                            background: 'var(--dev-card)',
                          }}
                        >
                          <Icon size={18} color="var(--dev-link)" />
                          <div>
                            <div style={{ fontSize: 14.5, fontWeight: 600 }}>
                              {title} <span className="arrow-shift">→</span>
                            </div>
                            <div style={{ fontSize: 13, color: 'var(--dev-text-muted)', marginTop: 2 }}>
                              {desc}
                            </div>
                          </div>
                        </Link>
                      ),
                    )}
                  </div>
                </div>
              </div>
            </section>
          </>
        ) : (
          /* Single Markdown Doc Reader */
          <section style={{ padding: '32px 0 48px' }}>
            <div className="container">
              <div style={{ marginBottom: 20, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
                <Link
                  to="/docs"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13.5, color: 'var(--dev-link)' }}
                >
                  <ArrowLeft size={14} /> Back to Developer Portal
                </Link>
                {activeDoc && (
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12, color: 'var(--dev-text-muted)' }}>
                    {activeDoc.path} · {activeDoc.status} · {activeDoc.wordCount} words
                  </span>
                )}
              </div>

              <div className="doc-reader-grid">
                {/* Left Doc Sidebar */}
                <aside
                  style={{
                    position: 'sticky',
                    top: 'calc(var(--dev-nav-height) + 20px)',
                    maxHeight: 'calc(100vh - 96px)',
                    overflowY: 'auto',
                    paddingRight: 8,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--dev-text-muted)', marginBottom: 6 }}>
                    Repository Docs
                  </div>
                  {ALL_DOCS.map((d) => (
                    <Link
                      key={d.slug}
                      to={`/docs/${d.slug}`}
                      style={{
                        padding: '6px 10px',
                        borderRadius: 6,
                        fontSize: 12.5,
                        lineHeight: 1.35,
                        background: d.slug === slug ? 'var(--dev-surface)' : 'transparent',
                        color: d.slug === slug ? 'var(--dev-link)' : 'var(--dev-text-secondary)',
                        fontWeight: d.slug === slug ? 600 : 400,
                      }}
                    >
                      {d.title}
                    </Link>
                  ))}
                </aside>

                {/* Center Markdown Content */}
                <article style={{ minWidth: 0 }}>
                  {loading && (
                    <div className="skeleton-card" style={{ height: 380, opacity: 0.35 }} />
                  )}
                  {error && (
                    <div
                      style={{
                        border: '1px solid rgba(242, 76, 83, 0.45)',
                        borderRadius: 12,
                        padding: 24,
                        background: 'var(--dev-surface)',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                        <FileCode2 size={18} color="#F24C53" />
                        <strong>{error}</strong>
                      </div>
                      <button type="button" className="btn btn-primary" onClick={() => navigate('/library')}>
                        Browse library
                      </button>
                    </div>
                  )}
                  {!loading && !error && docBody && (
                    <div className="md-prose">
                      <ReactMarkdown
                        remarkPlugins={[remarkGfm]}
                        components={{
                          h2: ({ children }) => {
                            const id = slugifyHeading(getNodeText(children));
                            return <h2 id={id}>{children}</h2>;
                          },
                          h3: ({ children }) => {
                            const id = slugifyHeading(getNodeText(children));
                            return <h3 id={id}>{children}</h3>;
                          },
                          a: ({ href = '', children }) => {
                            if (/^https?:\/\//.test(href)) {
                              return (
                                <a href={href} target="_blank" rel="noreferrer">
                                  {children}
                                </a>
                              );
                            }
                            if (href.startsWith('#')) {
                              return <a href={href}>{children}</a>;
                            }
                            // Attempt relative markdown link resolution against docs-index
                            const cleaned = href.split('#')[0].replace(/^\.\//, '');
                            const match = ALL_DOCS.find(
                              (d) =>
                                d.path === cleaned ||
                                d.path.endsWith('/' + cleaned.replace(/^(\.\.\/)+/, '')),
                            );
                            if (match) {
                              return <Link to={`/docs/${match.slug}`}>{children}</Link>;
                            }
                            return (
                              <a
                                href={`https://github.com/chauhanaman41/Bug-Time-Machine-repository/blob/main/${cleaned.replace(/^(\.\.\/)+/, '')}`}
                                target="_blank"
                                rel="noreferrer"
                              >
                                {children}
                              </a>
                            );
                          },
                        }}
                      >
                        {docBody.content}
                      </ReactMarkdown>

                      <div
                        style={{
                          marginTop: 40,
                          paddingTop: 20,
                          borderTop: '1px solid var(--dev-border)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          gap: 16,
                          flexWrap: 'wrap',
                        }}
                      >
                        {prevDoc ? (
                          <Link
                            to={`/docs/${prevDoc.slug}`}
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 8, textDecoration: 'none' }}
                          >
                            <ArrowLeft size={15} /> {prevDoc.title}
                          </Link>
                        ) : (
                          <span />
                        )}
                        {nextDoc && (
                          <Link
                            to={`/docs/${nextDoc.slug}`}
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 8, textDecoration: 'none' }}
                          >
                            {nextDoc.title} <ArrowRight size={15} />
                          </Link>
                        )}
                      </div>
                    </div>
                  )}
                </article>

                {/* Right TOC */}
                <aside
                  className="doc-toc"
                  style={{
                    position: 'sticky',
                    top: 'calc(var(--dev-nav-height) + 20px)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--dev-text-muted)' }}>
                    On this page
                  </div>
                  {(activeDoc?.headings ?? []).length === 0 ? (
                    <span style={{ fontSize: 12.5, color: 'var(--dev-text-muted)' }}>No subheadings</span>
                  ) : (
                    activeDoc?.headings.map((h) => (
                      <a
                        key={`${h.id}-${h.level}`}
                        href={`#${h.id}`}
                        style={{
                          fontSize: 12.5,
                          color: 'var(--dev-text-secondary)',
                          paddingLeft: h.level === 3 ? 12 : 0,
                          lineHeight: 1.38,
                        }}
                      >
                        {h.text}
                      </a>
                    ))
                  )}
                </aside>
              </div>
            </div>
          </section>
        )}
      </main>

      <DevFooter mode={themeMode} onChangeMode={setThemeMode} />
    </div>
  );
};
