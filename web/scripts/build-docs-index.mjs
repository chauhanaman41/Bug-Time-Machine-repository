import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(WEB_ROOT, '..');
const INDEX_OUT = path.join(WEB_ROOT, 'src', 'data', 'docs-index.json');
const CONTENT_DIR = path.join(WEB_ROOT, 'public', 'doc-content');

const SKIP_FILES = new Set(['.gitignore']);

function collectMarkdown(dir, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      collectMarkdown(full, out);
    } else if (entry.isFile() && entry.name.endsWith('.md') && !SKIP_FILES.has(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

function toSlug(relPath) {
  return relPath
    .replace(/\.md$/i, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function inferType(rel) {
  if (rel.startsWith('docs/evidence/')) {
    if (rel.includes('review')) return 'Review';
    return 'Evidence';
  }
  if (rel === 'accuracy-improvement.md' || rel === 'conversation.md') return 'Review';
  if (rel.startsWith('docs/foundation/') || rel.startsWith('docs/recorder/') || rel.startsWith('docs/reproduction/') || rel.startsWith('docs/backend/') || rel.startsWith('docs/validation/') || rel.startsWith('docs/development/')) {
    return 'Spec';
  }
  if (/^\d{2}\./.test(rel)) return 'Plan';
  return 'Guide';
}

function inferModules(rel, content) {
  const lower = (rel + ' ' + content.slice(0, 1800)).toLowerCase();
  const mods = [];
  if (/(recorder|flight_recorder|event_protocol|ipc|unix|ring|spool|detection|sdk|08\.|09\.|10\.|11\.)/.test(lower)) mods.push('recorder');
  if (/(privacy|srpd|canary|policy|default-deny|12\.)/.test(lower)) mods.push('privacy');
  if (/(capsule|signature|kms|ecdsa|sha-256|integrity|13\.)/.test(lower)) mods.push('capsule');
  if (/(reconstruct|hypothesis|strategy|ambiguity|holdout|accuracy|14\.)/.test(lower)) mods.push('reconstruct');
  if (/(replay|docker|cgroup|verif|bugsinpy|g6|15\.|16\.)/.test(lower)) mods.push('replay');
  if (/(aws|lambda|dynamodb|s3|sam|api|cloud|m3|17\.|18\.|19\.)/.test(lower)) mods.push('cloud');
  if (/(cli|tui|console|operator|submission|20\.)/.test(lower)) mods.push('cli');
  return mods.length ? [...new Set(mods)].slice(0, 4) : ['recorder'];
}

function inferStatus(rel, content) {
  const head = content.slice(0, 600).toLowerCase();
  if (rel.includes('g6_host2')) return 'User-Reported';
  if (rel.includes('bugsinpy_pilot')) return 'Draft Pilot';
  if (rel.includes('m3_multirole') || rel.includes('m3_aws_live')) return 'Verified & Torn Down';
  if (rel.includes('accuracy-review') || rel.includes('local_submission') || rel.includes('open_platform') || rel.includes('implementation_run')) return 'Verified Local';
  if (rel.includes('build_review')) return 'Review';
  if (head.includes('adr-043')) return 'ADR Baseline';
  return 'Spec';
}

function inferDate(rel, content) {
  const iso = rel.match(/(2026-\d{2}-\d{2})/);
  if (iso) return iso[1];
  const body = content.match(/(2026-\d{2}-\d{2})/);
  if (body) return body[1];
  if (content.includes('19 December 2026')) return '2026-12-19';
  if (content.includes('14 December 2026')) return '2026-12-14';
  return '2026-12-20';
}

function formatDateLabel(iso) {
  const [y, m, d] = iso.split('-');
  const months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  const idx = Math.max(0, Math.min(11, Number(m) - 1));
  return `${months[idx]} ${Number(d)}, ${y}`;
}

function inferSurface(rel) {
  if (rel.includes('aws') || rel.includes('backend') || rel.includes('m3_')) return 'AWS';
  if (rel.includes('docker') || rel.includes('replay') || rel.includes('g6') || rel.includes('bugsinpy')) return 'Docker';
  return 'Local';
}

function extractTitle(rel, lines) {
  for (const line of lines) {
    const m = line.match(/^#\s+(.+?)\s*$/);
    if (m) return m[1].replace(/[*`]/g, '');
  }
  return path.basename(rel, '.md').replace(/[_-]+/g, ' ');
}

function extractExcerpt(lines) {
  const chunks = [];
  let inFence = false;
  for (const line of lines) {
    const t = line.trim();
    if (t.startsWith('```')) { inFence = !inFence; continue; }
    if (inFence || !t || t.startsWith('#') || t.startsWith('|') || t.startsWith('>') || t.startsWith('![') || t.startsWith('---')) continue;
    const cleaned = t
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/[*_`]/g, '')
      .trim();
    if (cleaned.length > 20) chunks.push(cleaned);
    if (chunks.join(' ').length > 220) break;
  }
  const joined = chunks.join(' ').trim();
  return joined.length > 220 ? joined.slice(0, 217).trimEnd() + '…' : joined;
}

function extractHeadings(lines) {
  const headings = [];
  let inFence = false;
  for (const line of lines) {
    if (line.trim().startsWith('```')) { inFence = !inFence; continue; }
    if (inFence) continue;
    const m = line.match(/^(#{2,3})\s+(.+?)\s*$/);
    if (!m) continue;
    const text = m[2].replace(/[*`]/g, '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1');
    const id = text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    if (id) headings.push({ level: m[1].length, text, id });
  }
  return headings.slice(0, 24);
}

// Read-only scan of root *.md and docs/**/*.md (never writes outside web/)
const rootMds = fs
  .readdirSync(REPO_ROOT, { withFileTypes: true })
  .filter((e) => e.isFile() && e.name.endsWith('.md'))
  .map((e) => path.join(REPO_ROOT, e.name));
const docsMds = collectMarkdown(path.join(REPO_ROOT, 'docs'));
const allFiles = [...rootMds, ...docsMds].sort();

fs.mkdirSync(path.dirname(INDEX_OUT), { recursive: true });
fs.rmSync(CONTENT_DIR, { recursive: true, force: true });
fs.mkdirSync(CONTENT_DIR, { recursive: true });

const records = [];
const seenSlugs = new Set();

for (const file of allFiles) {
  const rel = path.relative(REPO_ROOT, file).replace(/\\/g, '/');
  // Never publish local conversation notes. Preserve the existing public route.
  const raw = rel === 'conversation.md' ? '# Project results\n\nSee [the accuracy review](/docs/docs-evidence-accuracy-review) for public measurements.' : fs.readFileSync(file, 'utf-8').replace(/^\uFEFF/, '');
  const lines = raw.split(/\r?\n/);
  let slug = toSlug(rel);
  if (seenSlugs.has(slug)) slug = slug + '-doc';
  seenSlugs.add(slug);

  const dateIso = inferDate(rel, raw);
  const numMatch = path.basename(rel).match(/^(\d{2})[.,]/);
  const docNumber = numMatch ? numMatch[1] : null;
  const title = extractTitle(rel, lines);
  const type = inferType(rel);
  const status = inferStatus(rel, raw);
  const modules = inferModules(rel, raw);
  const surface = inferSurface(rel);
  const excerpt = extractExcerpt(lines);
  const headings = extractHeadings(lines);
  const verifiedOnly = status === 'Verified Local' || status === 'Verified & Torn Down';
  const wordCount = raw.split(/\s+/).filter(Boolean).length;

  records.push({
    slug,
    docNumber,
    path: rel,
    title,
    type,
    status,
    modules,
    surface,
    dateIso,
    dateLabel: formatDateLabel(dateIso),
    excerpt,
    headings,
    verifiedOnly,
    wordCount,
    format: 'MD',
  });

  fs.writeFileSync(
    path.join(CONTENT_DIR, `${slug}.json`),
    JSON.stringify({ slug, path: rel, title, content: raw }),
    'utf-8',
  );
}

// Sort newest evidence/reviews first, then numbered specs in order
records.sort((a, b) => {
  const priority = { Evidence: 0, Review: 1, Guide: 2, Spec: 3, Plan: 4 };
  if (a.type !== b.type) return (priority[a.type] ?? 9) - (priority[b.type] ?? 9);
  if (a.dateIso !== b.dateIso) return b.dateIso.localeCompare(a.dateIso);
  return (a.docNumber ?? a.slug).localeCompare(b.docNumber ?? b.slug);
});

fs.writeFileSync(INDEX_OUT, JSON.stringify({ generatedCount: records.length, docs: records }, null, 2), 'utf-8');
console.log(`Generated BTM docs index: ${records.length} documents -> ${path.relative(REPO_ROOT, INDEX_OUT)}`);
