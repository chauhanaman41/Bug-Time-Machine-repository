import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Search } from 'lucide-react';
import { BrandLockup } from './Brand';

interface DevNavbarProps {
  onOpenSearch: () => void;
  theme: 'dark' | 'light';
}

export const DevNavbar: React.FC<DevNavbarProps> = ({ onOpenSearch, theme }) => (
  <header className="dev-nav">
    <div className="dev-nav-inner">
      <div style={{ display: 'flex', alignItems: 'center', gap: 20 }}>
        <Link to="/docs" aria-label="Bug Time Machine Developer Portal">
          <BrandLockup tone={theme === 'light' ? 'light' : 'dark'} subLabel="Developer" size="sm" />
        </Link>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, fontSize: 13.5, color: 'var(--dev-text-secondary)' }}>
          <Link to="/library">Library</Link>
          <Link to="/gates">Gates & API</Link>
        </div>
      </div>

      <button type="button" className="dev-search-trigger" onClick={onOpenSearch}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
          <Search size={15} strokeWidth={1.6} />
          <span>Search specs, evidence, CLI…</span>
        </span>
        <span style={{ display: 'inline-flex', gap: 4 }}>
          <span className="keycap">⌘</span>
          <span className="keycap">K</span>
        </span>
      </button>

      <Link
        to="/"
        style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 13, color: 'var(--dev-text-secondary)', whiteSpace: 'nowrap' }}
      >
        <ArrowLeft size={14} /> Overview
      </Link>
    </div>
  </header>
);
