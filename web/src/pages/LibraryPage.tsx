import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ChevronDown, ChevronRight, X } from 'lucide-react';
import docsIndex from '../data/docs-index.json';
import { BTM_MODULES, MODULE_MAP } from '../data/btmData';
import { ModuleIcon, type ModuleKey } from '../components/Brand';
import { Footer } from '../components/Footer';
import { Navbar } from '../components/Navbar';
import { CoverArt } from '../components/Visuals';

interface DocRecord {
  slug: string;
  path: string;
  title: string;
  type: string;
  status: string;
  modules: string[];
  surface: string;
  dateLabel: string;
  excerpt: string;
  verifiedOnly: boolean;
}

const ALL_DOCS = docsIndex.docs as DocRecord[];
const ALL_TYPES = [...new Set(ALL_DOCS.map((d) => d.type))];
const ALL_STATUSES = [...new Set(ALL_DOCS.map((d) => d.status))];
const ALL_SURFACES = [...new Set(ALL_DOCS.map((d) => d.surface))];

const FilterGroup: React.FC<{
  title: string;
  options: { value: string; label: string }[];
  selected: string[];
  onToggle: (val: string) => void;
}> = ({ title, options, selected, onToggle }) => {
  const [open, setOpen] = useState(true);
  return (
    <div style={{ borderTop: '1px solid var(--border-light-subtle)', paddingTop: 14 }}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        style={{
          display: 'flex',
          width: '100%',
          justifyContent: 'space-between',
          alignItems: 'center',
          background: 'transparent',
          border: 'none',
          padding: 0,
          fontSize: 13.5,
          fontWeight: 700,
          color: 'var(--text-on-light-primary)',
          cursor: 'pointer',
          marginBottom: open ? 10 : 0,
        }}
      >
        <span>{title}</span>
        {open ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
      </button>
      {open && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {options.map((opt) => (
            <label
              key={opt.value}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                fontSize: 13.5,
                color: 'var(--text-on-light-secondary)',
                cursor: 'pointer',
              }}
            >
              <input
                type="checkbox"
                checked={selected.includes(opt.value)}
                onChange={() => onToggle(opt.value)}
                style={{ accentColor: '#1060FF', width: 15, height: 15 }}
              />
              <span>{opt.label}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
};

export const LibraryPage: React.FC<{ onOpenSearch: () => void }> = ({ onOpenSearch }) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const query = searchParams.get('q') ?? '';
  const verifiedOnly = searchParams.get('verified') === '1';
  const selMods = searchParams.getAll('module');
  const selTypes = searchParams.getAll('type');
  const selStatuses = searchParams.getAll('status');
  const selSurfaces = searchParams.getAll('surface');

  const updateParam = (key: string, values: string[] | string | null) => {
    const next = new URLSearchParams(searchParams);
    next.delete(key);
    if (Array.isArray(values)) {
      values.forEach((v) => next.append(key, v));
    } else if (values) {
      next.set(key, values);
    }
    setSearchParams(next, { replace: true });
  };

  const toggleMulti = (key: string, current: string[], val: string) => {
    const next = current.includes(val) ? current.filter((x) => x !== val) : [...current, val];
    updateParam(key, next);
  };

  const clearAll = () => {
    setSearchParams({}, { replace: true });
  };

  // Brief shimmer skeleton transition on filter updates
  const filterKey = searchParams.toString();
  useEffect(() => {
    setLoading(true);
    const id = window.setTimeout(() => setLoading(false), 180);
    return () => window.clearTimeout(id);
  }, [filterKey]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return ALL_DOCS.filter((d) => {
      if (verifiedOnly && !d.verifiedOnly) return false;
      if (selMods.length && !selMods.some((m) => d.modules.includes(m))) return false;
      if (selTypes.length && !selTypes.includes(d.type)) return false;
      if (selStatuses.length && !selStatuses.includes(d.status)) return false;
      if (selSurfaces.length && !selSurfaces.includes(d.surface)) return false;
      if (q) {
        const hay = `${d.title} ${d.excerpt} ${d.path} ${d.status} ${d.type}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [query, verifiedOnly, selMods, selTypes, selStatuses, selSurfaces]);

  const hasFilters =
    Boolean(query) ||
    verifiedOnly ||
    selMods.length > 0 ||
    selTypes.length > 0 ||
    selStatuses.length > 0 ||
    selSurfaces.length > 0;

  return (
    <div style={{ background: 'var(--bg-light-canvas)', minHeight: '100vh', color: 'var(--text-on-light-primary)' }}>
      <Navbar onOpenSearch={onOpenSearch} />

      <main>
        {/* Light Header with minimalist diagonal hatched line-art accent */}
        <section
          style={{
            borderBottom: '1px solid var(--border-light-subtle)',
            padding: '52px 0 40px',
            position: 'relative',
            overflow: 'hidden',
          }}
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 420 200"
            style={{
              position: 'absolute',
              right: 0,
              top: 0,
              height: '100%',
              width: 360,
              opacity: 0.22,
              pointerEvents: 'none',
            }}
          >
            {Array.from({ length: 18 }).map((_, i) => (
              <line
                key={i}
                x1={i * 26 - 40}
                y1="200"
                x2={i * 26 + 130}
                y2="0"
                stroke="#0C0D10"
                strokeWidth="1"
              />
            ))}
          </svg>
          <div className="container" style={{ position: 'relative', zIndex: 1 }}>
            <p className="eyebrow eyebrow-light">Resource Library</p>
            <h1 style={{ fontSize: 'clamp(34px, 4vw, 48px)', fontWeight: 700, letterSpacing: '-0.025em', margin: '0 0 12px' }}>
              Specs, evidence &amp; reviews
            </h1>
            <p className="body-light" style={{ maxWidth: 640 }}>
              Every Markdown specification, milestone plan, pilot report, and independent review in
              the repository—indexed read-only for instant filtering.
            </p>
          </div>
        </section>

        {/* Filter Sidebar + 3-Column Card Grid */}
        <section style={{ padding: '40px 0 80px' }}>
          <div className="container">
            <div className="lib-layout">
              <aside className="lib-sidebar" aria-label="Library filters">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong style={{ fontSize: 14 }}>
                    {results.length} {results.length === 1 ? 'document' : 'documents'} found
                  </strong>
                  {hasFilters && (
                    <button
                      type="button"
                      onClick={clearAll}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                        background: 'transparent',
                        border: 'none',
                        color: '#1060FF',
                        fontSize: 13,
                        fontWeight: 600,
                        cursor: 'pointer',
                        padding: 0,
                      }}
                    >
                      <X size={13} /> Clear filters
                    </button>
                  )}
                </div>

                <input
                  type="search"
                  className="lib-input"
                  placeholder="Filter by title, path, keyword…"
                  value={query}
                  onChange={(e) => updateParam('q', e.target.value || null)}
                  aria-label="Filter resources"
                />

                <label
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 10,
                    fontSize: 13.5,
                    fontWeight: 600,
                    cursor: 'pointer',
                    padding: '10px 12px',
                    borderRadius: 8,
                    background: 'var(--bg-light-subtle)',
                    border: '1px solid var(--border-light-subtle)',
                  }}
                >
                  <span>Verified evidence only</span>
                  <input
                    type="checkbox"
                    checked={verifiedOnly}
                    onChange={(e) => updateParam('verified', e.target.checked ? '1' : null)}
                    style={{ accentColor: '#1060FF', width: 16, height: 16 }}
                  />
                </label>

                <FilterGroup
                  title="Module"
                  options={BTM_MODULES.map((m) => ({ value: m.key, label: m.name }))}
                  selected={selMods}
                  onToggle={(v) => toggleMulti('module', selMods, v)}
                />
                <FilterGroup
                  title="Type"
                  options={ALL_TYPES.map((t) => ({ value: t, label: t }))}
                  selected={selTypes}
                  onToggle={(v) => toggleMulti('type', selTypes, v)}
                />
                <FilterGroup
                  title="Status"
                  options={ALL_STATUSES.map((s) => ({ value: s, label: s }))}
                  selected={selStatuses}
                  onToggle={(v) => toggleMulti('status', selStatuses, v)}
                />
                <FilterGroup
                  title="Surface"
                  options={ALL_SURFACES.map((s) => ({ value: s, label: s }))}
                  selected={selSurfaces}
                  onToggle={(v) => toggleMulti('surface', selSurfaces, v)}
                />
              </aside>

              <div>
                {loading ? (
                  <div className="lib-grid" aria-busy="true">
                    {Array.from({ length: 6 }).map((_, i) => (
                      <div key={i} className="skeleton-card" />
                    ))}
                  </div>
                ) : results.length === 0 ? (
                  <div
                    style={{
                      border: '1px solid var(--border-light-subtle)',
                      borderRadius: 12,
                      padding: 40,
                      textAlign: 'center',
                    }}
                  >
                    <h2 style={{ fontSize: 18, margin: '0 0 8px' }}>No matching documents</h2>
                    <p className="body-light" style={{ marginBottom: 18 }}>
                      Clear one or more filters to view all {ALL_DOCS.length} repository documents.
                    </p>
                    <button type="button" className="btn btn-primary" onClick={clearAll}>
                      Reset filters
                    </button>
                  </div>
                ) : (
                  <div className="lib-grid">
                    {results.map((doc) => {
                      const primaryMod = (doc.modules[0] ?? 'recorder') as ModuleKey;
                      return (
                        <button
                          key={doc.slug}
                          type="button"
                          className="lib-card"
                          onClick={() => navigate(`/docs/${doc.slug}`)}
                        >
                          <CoverArt
                            module={primaryMod}
                            eyebrow={`${doc.dateLabel} | ${doc.type}`}
                            aspect="16 / 9"
                          />
                          <div className="lib-card-body">
                            <div className="meta-upper">
                              {doc.dateLabel} | {doc.type}
                            </div>
                            <h2 className="lib-card-title">{doc.title}</h2>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 'auto' }}>
                              {doc.modules.slice(0, 3).map((mk) => {
                                const modKey = mk as ModuleKey;
                                return (
                                  <span key={mk} className="lib-tag-pill">
                                    <ModuleIcon module={modKey} size={12} />
                                    <span>{MODULE_MAP[modKey]?.name ?? mk}</span>
                                  </span>
                                );
                              })}
                            </div>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
};
