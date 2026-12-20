import React, { useEffect, useState } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { CommandPalette } from './components/CommandPalette';
import { AboutPage } from './pages/AboutPage';
import { DocsPortalPage } from './pages/DocsPortalPage';
import { GatesAndSpecsPage } from './pages/GatesAndSpecsPage';
import { LandingPage } from './pages/LandingPage';
import { LibraryPage } from './pages/LibraryPage';

const ScrollManager: React.FC = () => {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      const target = document.getElementById(hash.slice(1));
      if (target) {
        target.scrollIntoView({ behavior: 'smooth' });
        return;
      }
    }
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, [pathname, hash]);
  return null;
};

export const App: React.FC = () => {
  const [searchOpen, setSearchOpen] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen((cur) => !cur);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  return (
    <>
      <ScrollManager />
      <Routes>
        <Route path="/" element={<LandingPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="/docs" element={<DocsPortalPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="/docs/:slug" element={<DocsPortalPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="/library" element={<LibraryPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="/gates" element={<GatesAndSpecsPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="/about" element={<AboutPage onOpenSearch={() => setSearchOpen(true)} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <CommandPalette open={searchOpen} onClose={() => setSearchOpen(false)} />
    </>
  );
};

export default App;
