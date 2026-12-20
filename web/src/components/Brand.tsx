import React from 'react';

export type ModuleKey =
  | 'recorder'
  | 'privacy'
  | 'capsule'
  | 'reconstruct'
  | 'replay'
  | 'cloud'
  | 'cli';

export const MODULE_COLORS: Record<ModuleKey, string> = {
  recorder: '#7B42BC',
  privacy: '#F24C53',
  capsule: '#FFCF25',
  reconstruct: '#02A8EF',
  replay: '#00CA8E',
  cloud: '#1563FF',
  cli: '#E03875',
};

interface BrandLockupProps {
  tone?: 'dark' | 'light';
  subLabel?: string;
  size?: 'sm' | 'md';
}

export const BrandMark: React.FC<{ color: string; size?: number }> = ({
  color,
  size = 28,
}) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 28 28"
    fill="none"
    aria-hidden="true"
  >
    {/* Crisp angular rewind-shield monogram symbolizing deterministic capture + replay */}
    <path
      d="M14 2L24.5 8V20L14 26L3.5 20V8L14 2Z"
      stroke={color}
      strokeWidth="2.1"
      strokeLinejoin="miter"
    />
    <path
      d="M14 7.5V14L19 16.8"
      stroke={color}
      strokeWidth="2.1"
      strokeLinecap="square"
    />
    <path
      d="M9.2 10.6L6.8 14L9.2 17.4"
      stroke={color}
      strokeWidth="2.1"
      strokeLinecap="square"
      strokeLinejoin="miter"
    />
    <rect x="12.7" y="12.7" width="2.6" height="2.6" fill={color} />
  </svg>
);

export const BrandLockup: React.FC<BrandLockupProps> = ({
  tone = 'dark',
  subLabel,
  size = 'md',
}) => {
  const color = tone === 'light' ? '#000000' : '#FFFFFF';
  const subColor = tone === 'light' ? '#4B505D' : '#C4C8D4';
  const iconSize = size === 'sm' ? 24 : 28;
  return (
    <span className="brand-lockup" style={{ color }}>
      <BrandMark color={color} size={iconSize} />
      <span
        className="brand-wordmark"
        style={{ fontSize: size === 'sm' ? '16px' : '19px', color }}
      >
        Bug Time Machine
      </span>
      {subLabel && (
        <span className="brand-sublabel" style={{ color: subColor }}>
          {subLabel}
        </span>
      )}
    </span>
  );
};

export const ModuleIcon: React.FC<{ module: ModuleKey; size?: number }> = ({
  module,
  size = 20,
}) => {
  const c = MODULE_COLORS[module];
  switch (module) {
    case 'recorder':
      // Bounded ring segments
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <circle cx="12" cy="12" r="8.5" stroke={c} strokeWidth="2" strokeDasharray="10 4" />
          <circle cx="12" cy="12" r="3.2" fill={c} />
        </svg>
      );
    case 'privacy':
      // Diamond default-deny shield
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M12 2.5L21 12L12 21.5L3 12L12 2.5Z" stroke={c} strokeWidth="2" />
          <path d="M12 7.5V12.5" stroke={c} strokeWidth="2" strokeLinecap="square" />
          <rect x="10.9" y="14.5" width="2.2" height="2.2" fill={c} />
        </svg>
      );
    case 'capsule':
      // Sealed cube envelope
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M12 2.5L20.5 7.2V16.8L12 21.5L3.5 16.8V7.2L12 2.5Z" stroke={c} strokeWidth="2" />
          <path d="M3.5 7.2L12 12L20.5 7.2M12 12V21.5" stroke={c} strokeWidth="1.8" />
        </svg>
      );
    case 'reconstruct':
      // Split search nodes
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="3" y="4" width="7" height="7" stroke={c} strokeWidth="2" />
          <rect x="14" y="4" width="7" height="7" fill={c} />
          <rect x="8.5" y="13.5" width="7" height="7" stroke={c} strokeWidth="2" />
          <path d="M10 7.5H14M12 11V13.5" stroke={c} strokeWidth="1.8" />
        </svg>
      );
    case 'replay':
      // Isolated container play-rewind
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="3" y="3" width="18" height="18" rx="3" stroke={c} strokeWidth="2" />
          <path d="M10 8.2L16.2 12L10 15.8V8.2Z" fill={c} />
        </svg>
      );
    case 'cloud':
      // Control plane twin bars + node
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M4 15.5L12 20L20 15.5M4 11.5L12 16L20 11.5M12 3L20 7.5L12 12L4 7.5L12 3Z" stroke={c} strokeWidth="2" strokeLinejoin="miter" />
        </svg>
      );
    case 'cli':
      // Terminal prompt block
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="2.5" y="4" width="19" height="16" rx="2.5" stroke={c} strokeWidth="2" />
          <path d="M7 9.5L10.2 12L7 14.5M12 14.5H16.5" stroke={c} strokeWidth="2" strokeLinecap="square" />
        </svg>
      );
  }
};
