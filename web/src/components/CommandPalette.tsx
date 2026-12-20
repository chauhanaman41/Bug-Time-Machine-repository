import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search } from 'lucide-react';
import docsIndex from '../data/docs-index.json';
import { CLI_COMMANDS, GATE_ROWS } from '../data/btmData';
import { ModuleIcon, type ModuleKey } from './Brand';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
}

interface SearchItem {
  id: string;
  label: string;
  meta: string;
  to: string;
  module?: ModuleKey;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({ open, onClose }) => {
  const [query, setQuery] = useState('');
  const [cursor, setCursor] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();

  const items = useMemo<SearchItem[]>(() => {
    const docItems: SearchItem[] = docsIndex.docs.map((d) => ({
      id: `doc-${d.slug}`,
      label: d.title,
      meta: `${d.type} · ${d.path}`,
      to: `/docs/${d.slug}`,
      module: (d.modules[0] ?? 'recorder') as ModuleKey,
    }));
    const gateItems: SearchItem[] = GATE_ROWS.map((g) => ({
      id: `gate-${g.id}`,
      label: `Gate ${g.id} — ${g.scope}`,
      meta: g.status,
      to: `/gates`,
      module: 'replay',
    }));
    const cliItems: SearchItem[] = CLI_COMMANDS.map((c) => ({
      id: `cli-${c.command}`,
      label: c.command,
      meta: c.purpose,
      to: `/gates#cli`,
      module: 'cli',
    }));
    return [...docItems, ...gateItems, ...cliItems];
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items.slice(0, 10);
    return items
      .filter((it) => it.label.toLowerCase().includes(q) || it.meta.toLowerCase().includes(q))
      .slice(0, 12);
  }, [items, query]);

  useEffect(() => {
    if (open) {
      setQuery('');
      setCursor(0);
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  if (!open) return null;

  const choose = (item: SearchItem) => {
    onClose();
    navigate(item.to);
  };

  return (
    <div className="cmd-backdrop" onMouseDown={onClose} role="dialog" aria-modal="true" aria-label="Search documentation">
      <div className="cmd-modal" onMouseDown={(e) => e.stopPropagation()}>
        <div className="cmd-input-row">
          <Search size={18} color="#7C8292" />
          <input
            ref={inputRef}
            className="cmd-input"
            placeholder="Search 45+ specs, evidence reports, CLI commands, or gates…"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setCursor(0);
            }}
            onKeyDown={(e) => {
              if (e.key === 'Escape') onClose();
              if (e.key === 'ArrowDown') {
                e.preventDefault();
                setCursor((c) => Math.min(filtered.length - 1, c + 1));
              }
              if (e.key === 'ArrowUp') {
                e.preventDefault();
                setCursor((c) => Math.max(0, c - 1));
              }
              if (e.key === 'Enter' && filtered[cursor]) {
                choose(filtered[cursor]);
              }
            }}
          />
          <span className="keycap">ESC</span>
        </div>

        <div className="cmd-results">
          {filtered.length === 0 ? (
            <div style={{ padding: '24px 12px', textAlign: 'center', fontSize: 13.5, color: '#7C8292' }}>
              No matching documentation, gate, or command.
            </div>
          ) : (
            filtered.map((item, idx) => (
              <button
                key={item.id}
                type="button"
                className={`cmd-item ${idx === cursor ? 'active' : ''}`}
                onMouseEnter={() => setCursor(idx)}
                onClick={() => choose(item)}
              >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
                  {item.module && <ModuleIcon module={item.module} size={16} />}
                  <span style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 14, fontWeight: 600, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {item.label}
                    </div>
                    <div style={{ fontSize: 12, color: '#7C8292', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {item.meta}
                    </div>
                  </span>
                </span>
                <span style={{ fontSize: 12, color: '#4A8BFF' }}>→</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
