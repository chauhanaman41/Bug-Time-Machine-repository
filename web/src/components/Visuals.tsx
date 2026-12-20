import React, { useEffect, useRef } from 'react';
import { MODULE_COLORS, type ModuleKey } from './Brand';

/* 1. Volumetric diagonal hero light beams (~30° angle, crisp 1px vectors) */
export const HeroBeams: React.FC = () => (
  <svg
    aria-hidden="true"
    viewBox="0 0 1440 700"
    preserveAspectRatio="xMidYMid slice"
    style={{
      position: 'absolute',
      inset: 0,
      width: '100%',
      height: '100%',
      pointerEvents: 'none',
      zIndex: 0,
    }}
  >
    <defs>
      <linearGradient id="beamWash" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stopColor="#1E1B4B" stopOpacity="0.9" />
        <stop offset="45%" stopColor="#4C35DE" stopOpacity="0.45" />
        <stop offset="75%" stopColor="#9F7AEA" stopOpacity="0.18" />
        <stop offset="100%" stopColor="#0C0D10" stopOpacity="0" />
      </linearGradient>
      <radialGradient id="coreGlow" cx="50%" cy="32%" r="52%">
        <stop offset="0%" stopColor="#6D5CE7" stopOpacity="0.34" />
        <stop offset="55%" stopColor="#1E1B4B" stopOpacity="0.16" />
        <stop offset="100%" stopColor="#000000" stopOpacity="0" />
      </radialGradient>
    </defs>
    <rect width="1440" height="700" fill="url(#coreGlow)" />
    <polygon points="180,0 560,0 1080,700 620,700" fill="url(#beamWash)" opacity="0.55" />
    <polygon points="740,0 1020,0 1440,560 1200,700" fill="url(#beamWash)" opacity="0.35" />
    {[-80, 110, 320, 520, 760, 980, 1180].map((x, idx) => (
      <line
        key={x}
        x1={x}
        y1="0"
        x2={x + 430}
        y2="700"
        stroke="rgba(167, 139, 250, 0.35)"
        strokeWidth="1"
        opacity={0.4 + (idx % 3) * 0.2}
      />
    ))}
  </svg>
);

/* 2. Frosted 3D Glassmorphic Product Art (radial-masked into #0C0D10) */
export const GlassIsoArt: React.FC<{
  variant: 'capture' | 'replay' | 'accelerate' | 'optimize' | 'strengthen';
}> = ({ variant }) => {
  const palette: Record<typeof variant, { a: string; b: string; c: string; lines: string[] }> = {
    capture: {
      a: '#7B42BC',
      b: '#F24C53',
      c: '#4C35DE',
      lines: ['SO_PASSCRED: verified', 'gate_1b: allowlist_ok', 'ring: 16,384 slots'],
    },
    replay: {
      a: '#00CA8E',
      b: '#02A8EF',
      c: '#1563FF',
      lines: ['--network none', '--read-only --cap-drop ALL', 'verify: 5/5 fresh worker'],
    },
    accelerate: {
      a: '#7B42BC',
      b: '#02A8EF',
      c: '#1E1B4B',
      lines: ['POST /op (pure ASGI)', 'body_read: false', 'drop_mode: fail_open'],
    },
    optimize: {
      a: '#02A8EF',
      b: '#A855F7',
      c: '#1563FF',
      lines: ['compiler: v1.2', 'guided: 103/180 (0 FP)', 'ledger: 100 max + 5'],
    },
    strengthen: {
      a: '#00CA8E',
      b: '#FFCF25',
      c: '#4C35DE',
      lines: ['uid: 10001 (NoNewPrivs)', 'digest: linux/amd64', 'oracle: fixed_cleared'],
    },
  };
  const p = palette[variant];
  return (
    <div
      className="radial-visual-mask"
      style={{
        position: 'relative',
        width: '100%',
        maxWidth: 540,
        aspectRatio: '4 / 3',
        margin: '0 auto',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: `radial-gradient(circle at 52% 48%, ${p.a}33 0%, ${p.c}22 42%, transparent 72%)`,
      }}
    >
      <svg viewBox="0 0 480 360" width="100%" height="100%" aria-hidden="true">
        <defs>
          <linearGradient id={`g-${variant}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={p.a} stopOpacity="0.65" />
            <stop offset="100%" stopColor={p.b} stopOpacity="0.18" />
          </linearGradient>
        </defs>
        {/* Back frosted isometric slab */}
        <polygon
          points="240,56 410,136 240,216 70,136"
          fill="#141519"
          fillOpacity="0.72"
          stroke={p.a}
          strokeOpacity="0.45"
          strokeWidth="1.2"
        />
        {/* Mid translucent glass slab */}
        <polygon
          points="240,104 410,184 240,264 70,184"
          fill={`url(#g-${variant})`}
          stroke="rgba(255,255,255,0.28)"
          strokeWidth="1.2"
        />
        {/* Front glowing slab */}
        <polygon
          points="240,152 410,232 240,312 70,232"
          fill="#0F1117"
          fillOpacity="0.86"
          stroke={p.b}
          strokeOpacity="0.6"
          strokeWidth="1.3"
        />
        {/* Vertical light pillar connectors */}
        {[
          [240, 56, 152],
          [410, 136, 232],
          [70, 136, 232],
          [240, 216, 312],
        ].map(([x, y1, y2]) => (
          <line
            key={`${x}-${y1}`}
            x1={x}
            y1={y1}
            x2={x}
            y2={y2}
            stroke="rgba(255,255,255,0.18)"
            strokeDasharray="3 4"
            strokeWidth="1"
          />
        ))}
        {/* Floating cube beacon */}
        <polygon points="240,118 286,140 240,162 194,140" fill={p.b} fillOpacity="0.85" />
        <polygon points="194,140 240,162 240,210 194,188" fill={p.a} fillOpacity="0.65" />
        <polygon points="286,140 240,162 240,210 286,188" fill="#1C1E24" fillOpacity="0.9" stroke="rgba(255,255,255,0.25)" />
        {/* Monospace status callouts */}
        {p.lines.map((txt, idx) => (
          <g key={txt} transform={`translate(${idx === 1 ? 266 : 42}, ${72 + idx * 116})`}>
            <rect
              width={idx === 1 ? 192 : 186}
              height="28"
              rx="6"
              fill="rgba(12,13,16,0.88)"
              stroke="rgba(255,255,255,0.16)"
            />
            <circle cx="14" cy="14" r="3.5" fill={idx === 2 ? p.b : p.a} />
            <text
              x="25"
              y="18"
              fill="#E5E7EB"
              fontFamily="JetBrains Mono, monospace"
              fontSize="10.5"
            >
              {txt}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
};

/* 3. Radial Halftone Dot-Matrix Visual (magenta → violet → transparent) */
export const HalftoneMatrix: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = 520;
    const h = 390;
    canvas.width = w;
    canvas.height = h;
    ctx.clearRect(0, 0, w, h);

    const cx = w * 0.52;
    const cy = h * 0.5;
    const step = 18;
    for (let y = step / 2; y < h; y += step) {
      for (let x = step / 2; x < w; x += step) {
        const dx = (x - cx) / (w * 0.48);
        const dy = (y - cy) / (h * 0.48);
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist > 1.05) continue;
        const falloff = Math.max(0, 1 - dist);
        const wave = 0.85 + 0.15 * Math.sin(dist * 7.5);
        const r = 1.2 + Math.pow(falloff, 1.35) * 6.4 * wave;
        const hue = 312 - falloff * 48; // magenta -> violet
        ctx.fillStyle = `hsla(${hue}, 82%, ${58 + falloff * 12}%, ${0.18 + falloff * 0.78})`;
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-label="Radial structural-evidence halftone visualization"
      className="radial-visual-mask"
      style={{ width: '100%', maxWidth: 520, height: 'auto', display: 'block', margin: '0 auto' }}
    />
  );
};

/* 4. Curved Neon-Violet/Cyan Wireframe Lines for Dev Portal Hero */
export const DevWireframe: React.FC = () => (
  <svg
    aria-hidden="true"
    viewBox="0 0 1200 320"
    preserveAspectRatio="xMaxYMid slice"
    style={{
      position: 'absolute',
      inset: 0,
      width: '100%',
      height: '100%',
      pointerEvents: 'none',
      zIndex: 0,
      opacity: 0.6,
    }}
  >
    <defs>
      <linearGradient id="devLine" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stopColor="#38BDF8" stopOpacity="0" />
        <stop offset="45%" stopColor="#818CF8" stopOpacity="0.65" />
        <stop offset="100%" stopColor="#A855F7" stopOpacity="0.85" />
      </linearGradient>
    </defs>
    {Array.from({ length: 12 }).map((_, i) => (
      <path
        key={i}
        d={`M 320 ${28 + i * 24} C 640 ${-18 + i * 28}, 820 ${180 - i * 10}, 1240 ${16 + i * 26}`}
        fill="none"
        stroke="url(#devLine)"
        strokeWidth="1"
      />
    ))}
  </svg>
);

/* 5. Glowing Geometric Pixel-Grid Artwork */
export const PixelGridArt: React.FC = () => {
  const cells = [];
  for (let r = 0; r < 9; r++) {
    for (let c = 0; c < 12; c++) {
      const dist = Math.hypot(c - 6.2, r - 4.2);
      const active = (r * 7 + c * 11) % 5 !== 0 && dist < 6.4;
      if (!active) continue;
      const color =
        dist < 2.2 ? '#4A8BFF' : dist < 3.8 ? '#7B42BC' : dist < 5.1 ? '#00CA8E' : '#1C1E24';
      const opacity = Math.max(0.22, 1 - dist / 7.2);
      cells.push(
        <rect
          key={`${r}-${c}`}
          x={c * 34 + 18}
          y={r * 34 + 14}
          width="24"
          height="24"
          rx="5"
          fill={color}
          fillOpacity={opacity}
        />,
      );
    }
  }
  return (
    <svg
      viewBox="0 0 444 334"
      width="100%"
      aria-hidden="true"
      className="radial-visual-mask"
      style={{ maxWidth: 460, margin: '0 auto' }}
    >
      {cells}
    </svg>
  );
};

/* 6. Cohesive 16:9 / 16:10 Dark-Canvas Graphic Card Covers */
export const CoverArt: React.FC<{
  module: ModuleKey;
  eyebrow: string;
  aspect?: '16 / 9' | '16 / 10';
  compact?: boolean;
}> = ({ module, eyebrow, aspect = '16 / 9', compact = false }) => {
  const color = MODULE_COLORS[module];
  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        aspectRatio: aspect,
        background: `linear-gradient(135deg, #090A0E 0%, #141621 55%, ${color}33 100%)`,
        overflow: 'hidden',
        borderRadius: compact ? '8px' : '0px',
      }}
    >
      <svg
        viewBox="0 0 320 180"
        preserveAspectRatio="xMidYMid slice"
        style={{ width: '100%', height: '100%' }}
        aria-hidden="true"
      >
        <defs>
          <radialGradient id={`cov-${module}-${compact ? 's' : 'l'}`} cx="78%" cy="22%" r="68%">
            <stop offset="0%" stopColor={color} stopOpacity="0.52" />
            <stop offset="100%" stopColor="#0C0D10" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect width="320" height="180" fill={`url(#cov-${module}-${compact ? 's' : 'l'})`} />
        {[0, 1, 2, 3, 4].map((i) => (
          <line
            key={i}
            x1={-20 + i * 74}
            y1="180"
            x2={140 + i * 74}
            y2="0"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="1"
          />
        ))}
        <circle cx="256" cy="52" r="36" fill="none" stroke={color} strokeOpacity="0.5" strokeWidth="1.2" />
        <circle cx="256" cy="52" r="14" fill={color} fillOpacity="0.22" stroke={color} strokeWidth="1.2" />
      </svg>
      {!compact && (
        <span
          style={{
            position: 'absolute',
            left: 16,
            bottom: 14,
            fontFamily: 'var(--font-mono)',
            fontSize: 10.5,
            letterSpacing: '0.08em',
            textTransform: 'uppercase',
            color: '#E5E7EB',
            background: 'rgba(12,13,16,0.72)',
            border: '1px solid rgba(255,255,255,0.16)',
            borderRadius: 4,
            padding: '4px 8px',
          }}
        >
          {eyebrow}
        </span>
      )}
    </div>
  );
};
