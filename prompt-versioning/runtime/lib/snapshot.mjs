// M04-P01 v0.1.2 — immutable prompt snapshot + deterministic structure check.
// Synthetic fixtures only. No model calls, no network, no template execution.
// Dependency: yaml 2.9.1 (ISC), vendored under node_modules/yaml from the local
// host module copy; version locked in package.json + package-lock.json.
//
// v0.1.2 (P1 close-out for #360):
//  - Every rejection/issue message is a fixed literal; no input-derived string,
//    no parser error text, and no tag name is ever echoed. Issue evidence is a
//    fixed placeholder per rule (never the matched text).
//  - Lock is a single atomically-published file carrying {pid, nonce}; a missing,
//    unreadable or unrecognised lock fails closed and is never auto-removed.
//    Release only removes the lock when our own nonce still matches.
//  - Ref idempotency compares the full expected ref object (contract_version,
//    git_blob_sha1 included), not just the two content hashes.

import { createHash, randomBytes } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import YAML from '../vendor/yaml/dist/index.js';

export const CONTRACT_VERSION = 'M04-P01-1.2.0';
export const SECURITY_RULES = new Set(['R-SEC-02', 'R-SEC-03']);
export const RULE_SET = [
  'R-FMT-01',
  'R-SEC-02',
  'R-SEC-03',
  'R-TPL-01',
  'R-MDL-01',
  'R-CFG-01',
  'R-CACHE-01',
];

// Fixed evidence placeholder per rule. Never derived from input.
const RULE_EVIDENCE = {
  'R-FMT-01': '[CRLF]',
  'R-SEC-02': '[REDACTED]',
  'R-SEC-03': '[REDACTED]',
  'R-TPL-01': '[TEMPLATE_MARKER]',
  'R-MDL-01': '[FLOATING_MODEL_ALIAS]',
  'R-CFG-01': '[FORBIDDEN_REASONING_PARAM]',
  'R-CACHE-01': '[TIMESTAMP_LITERAL]',
};

export function sha256Hex(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

export function gitBlobSha1(buf) {
  const header = Buffer.from(`blob ${buf.length}\0`, 'utf8');
  return createHash('sha1').update(header).update(buf).digest('hex');
}

export function canonicalize(value) {
  if (Array.isArray(value)) return value.map(canonicalize);
  if (value && typeof value === 'object') {
    const out = {};
    for (const k of Object.keys(value).sort()) out[k] = canonicalize(value[k]);
    return out;
  }
  return value;
}

export function canonicalJson(value) {
  return JSON.stringify(canonicalize(value));
}

const META_CORE_TAGS = new Set([
  'tag:yaml.org,2002:str',
  'tag:yaml.org,2002:int',
  'tag:yaml.org,2002:float',
  'tag:yaml.org,2002:bool',
  'tag:yaml.org,2002:null',
  'tag:yaml.org,2002:seq',
  'tag:yaml.org,2002:map',
]);

function rejection(reason, message, detail) {
  return { ok: false, rejection: { reason, message, detail: detail ?? null } };
}

// Split raw bytes into frontmatter text + exact body bytes.
function splitFrontmatter(buf) {
  const text = buf.toString('utf8');
  if (Buffer.from(text, 'utf8').length !== buf.length) {
    return rejection('invalid_utf8', 'input is not valid UTF-8');
  }
  const lines = [];
  let start = 0;
  for (let i = 0; i < buf.length; i++) {
    if (buf[i] === 0x0a) {
      lines.push({ start, end: i + 1, contentEnd: i });
      start = i + 1;
    }
  }
  if (start < buf.length) lines.push({ start, end: buf.length, contentEnd: buf.length });

  const lineContent = (l) => {
    let s = l.start;
    let e = l.contentEnd;
    if (e > s && buf[e - 1] === 0x0d) e -= 1;
    if (s < e && buf[s] === 0xef && buf[s + 1] === 0xbb && buf[s + 2] === 0xbf) s += 3;
    return buf.subarray(s, e).toString('utf8');
  };

  if (lines.length === 0) return rejection('metadata_missing', 'empty file; YAML frontmatter is required');
  const first = lineContent(lines[0]);
  if (/^---[A-Za-z]/.test(first)) {
    return rejection('executable_frontmatter', 'executable frontmatter marker is not allowed; use plain "---" YAML frontmatter');
  }
  if (first !== '---') {
    return rejection('metadata_missing', 'file must start with a "---" YAML frontmatter block');
  }
  let closeIdx = -1;
  for (let i = 1; i < lines.length; i++) {
    if (lineContent(lines[i]) === '---') {
      closeIdx = i;
      break;
    }
  }
  if (closeIdx === -1) {
    return rejection('metadata_missing', 'frontmatter is not closed with a "---" line');
  }
  const fmStart = lines[0].end;
  const fmEnd = lines[closeIdx].start;
  const fmBytes = buf.subarray(fmStart, fmEnd);
  const bodyStart = lines[closeIdx].end;
  const bodyBytes = buf.subarray(bodyStart);
  return {
    ok: true,
    frontmatterText: fmBytes.toString('utf8'),
    bodyBytes,
    bodyText: bodyBytes.toString('utf8'),
    fullText: text,
  };
}

function parseMetadata(fm) {
  let doc;
  try {
    doc = YAML.parseDocument(fm.frontmatterText, {
      schema: 'core',
      uniqueKeys: true,
      strict: true,
      prettyErrors: false,
    });
  } catch {
    return rejection('metadata_invalid', 'metadata YAML could not be parsed');
  }
  if (doc.errors && doc.errors.length > 0) {
    return rejection('metadata_invalid', 'metadata YAML is invalid (syntax or duplicate key)');
  }
  let hasBadTag = false;
  let hasAlias = false;
  YAML.visit(doc, {
    Alias() {
      hasAlias = true;
    },
    Node(_key, node) {
      if (node.tag && !META_CORE_TAGS.has(node.tag)) hasBadTag = true;
    },
  });
  if (hasAlias) {
    return rejection('metadata_invalid', 'YAML anchors/aliases are not allowed in prompt metadata');
  }
  if (hasBadTag) {
    return rejection('metadata_invalid', 'non-core YAML tag is not allowed in prompt metadata (only core scalar/map/seq types)');
  }
  let meta;
  try {
    meta = doc.toJS({ maxAliasCount: 0 });
  } catch {
    return rejection('metadata_invalid', 'metadata could not be converted to plain data');
  }
  if (meta === null || typeof meta !== 'object' || Array.isArray(meta)) {
    return rejection('metadata_invalid', 'metadata must be a YAML mapping');
  }
  return { ok: true, metadata: meta };
}

function validateIdentity(meta) {
  const id = meta.prompt_id;
  if (typeof id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(id)) {
    return rejection('identity_invalid', 'prompt_id must be a string matching ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$');
  }
  const ver = meta.prompt_version;
  if (typeof ver !== 'string' || !/^\d+\.\d+\.\d+$/.test(ver)) {
    return rejection('identity_invalid', 'prompt_version must be a string in x.y.z form');
  }
  const model = meta.model;
  if (typeof model !== 'string' || model.trim() === '') {
    return rejection('identity_invalid', 'model must be a non-empty string');
  }
  let profile = meta.model_profile;
  if (profile === undefined) profile = 'standard';
  if (profile !== 'standard' && profile !== 'reasoning') {
    return rejection('identity_invalid', 'model_profile must be "standard" or "reasoning"');
  }
  const params = meta.params ?? meta.parameters;
  if (params !== undefined && (params === null || typeof params !== 'object' || Array.isArray(params))) {
    return rejection('identity_invalid', 'params/parameters must be a YAML mapping when present');
  }
  return { ok: true, identity: { prompt_id: id, prompt_version: ver, model, model_profile: profile, params: params ?? null } };
}

function positionOf(fullText, index) {
  const before = fullText.slice(0, index);
  const line = before.split('\n').length;
  const lastNl = before.lastIndexOf('\n');
  const column = index - lastNl;
  return { line, column };
}

function collectMatches(fullText, regex) {
  const out = [];
  const re = new RegExp(regex.source, regex.flags.includes('g') ? regex.flags : regex.flags + 'g');
  let m;
  while ((m = re.exec(fullText)) !== null) {
    out.push({ index: m.index });
    if (m[0].length === 0) re.lastIndex += 1;
  }
  return out;
}

// Issue evidence is a fixed placeholder per rule; message is a fixed literal.
function makeIssue(rule_id, severity, fullText, index, message) {
  const { line, column } = positionOf(fullText, index);
  return { rule_id, severity, line, column, evidence: RULE_EVIDENCE[rule_id], message };
}

export function checkRules(fullText, bodyText, identity) {
  const issues = [];

  // R-FMT-01: CRLF anywhere -> LF-only rule.
  const crlf = fullText.indexOf('\r\n');
  if (crlf !== -1) {
    issues.push(makeIssue('R-FMT-01', 'error', fullText, crlf, 'file contains CRLF line endings; LF only is required (raw bytes are never rewritten)'));
  }

  // R-SEC-02: hardcoded credential patterns (OWASP LLM07 static secret scan).
  const secretPatterns = [
    /\bsk-[A-Za-z0-9_-]{16,}/,
    /\bghp_[A-Za-z0-9]{20,}/,
    /\bAKIA[0-9A-Z]{16}\b/,
    /(?:api[_-]?key|apikey|secret|password|passwd|token)\s*[:=]\s*["']?[A-Za-z0-9_\-]{16,}/i,
  ];
  for (const re of secretPatterns) {
    for (const m of collectMatches(fullText, re)) {
      issues.push(makeIssue('R-SEC-02', 'error', fullText, m.index, 'possible hardcoded credential; snapshot save is refused and secrets must be referenced as ${env:NAME}'));
    }
  }

  // R-SEC-03: connection strings with embedded credentials.
  const connRe = /(?:postgres(?:ql)?|mysql|mongodb|redis|amqp):\/\/[^\s:@/]+:[^\s@/]+@/;
  for (const m of collectMatches(fullText, connRe)) {
    issues.push(makeIssue('R-SEC-03', 'error', fullText, m.index, 'connection string with embedded credentials is not allowed; snapshot save is refused'));
  }

  // R-TPL-01: executable template constructs.
  const tplRe = /<%(?!%)|<\?|\{\{[#/]/;
  for (const m of collectMatches(fullText, tplRe)) {
    issues.push(makeIssue('R-TPL-01', 'error', fullText, m.index, 'executable template construct is not allowed in a prompt file'));
  }

  // R-MDL-01: floating model alias.
  if (/(^|[-_.])(latest|stable|current)$/i.test(identity.model)) {
    const idx = fullText.indexOf(identity.model);
    issues.push(makeIssue('R-MDL-01', 'error', fullText, idx >= 0 ? idx : 0, 'floating model alias is not allowed; pin an exact model snapshot ID'));
  }

  // R-CFG-01: reasoning profile must not carry temperature/top_p.
  // The forbidden key names come from a fixed allowlist, never from input.
  if (identity.model_profile === 'reasoning' && identity.params) {
    const forbidden = Object.keys(identity.params).filter((k) => ['temperature', 'top_p', 'topP'].includes(k));
    for (const k of forbidden) {
      const idx = fullText.indexOf(k);
      issues.push(makeIssue('R-CFG-01', 'error', fullText, idx >= 0 ? idx : 0, `parameter ${k === 'topP' ? 'topP' : k} is forbidden under model_profile: reasoning`));
    }
  }

  // R-CACHE-01 (warning): volatile timestamp-like literal in the prompt body.
  const tsRe = /\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?/;
  for (const m of collectMatches(bodyText, tsRe)) {
    const offset = fullText.length - bodyText.length;
    issues.push(makeIssue('R-CACHE-01', 'warning', fullText, offset + m.index, 'possible volatile timestamp in prompt body; keep static prefixes free of changing values for KV-cache stability'));
  }

  issues.sort((a, b) => a.line - b.line || a.column - b.column || a.rule_id.localeCompare(b.rule_id));
  return issues;
}

export function evaluate(buf) {
  const fm = splitFrontmatter(buf);
  if (!fm.ok) return fm;
  const md = parseMetadata(fm);
  if (!md.ok) return md;
  const idRes = validateIdentity(md.metadata);
  if (!idRes.ok) return idRes;
  const issues = checkRules(fm.fullText, fm.bodyText, idRes.identity);
  const bodySha256 = sha256Hex(fm.bodyBytes);
  const rawSha256 = sha256Hex(buf);
  const gitSha1 = gitBlobSha1(buf);
  const promptSha256 = sha256Hex(Buffer.from(canonicalJson(md.metadata) + '\0' + bodySha256, 'utf8'));
  const errors = issues.filter((i) => i.severity === 'error').length;
  const warnings = issues.filter((i) => i.severity === 'warning').length;
  const securityIssues = issues.filter((i) => SECURITY_RULES.has(i.rule_id));
  return {
    ok: true,
    rejection: null,
    identity: idRes.identity,
    metadata: md.metadata,
    issues,
    securityIssues,
    summary: { errors, warnings },
    hashes: {
      prompt_sha256: promptSha256,
      raw_sha256: rawSha256,
      git_blob_sha1: gitSha1,
      body_sha256: bodySha256,
    },
    rawBytes: buf,
    bodyBytes: fm.bodyBytes,
  };
}

// ---------- path safety (P1-4) ----------

function lstatOrNull(p) {
  try {
    return fs.lstatSync(p);
  } catch (err) {
    if (err.code === 'ENOENT') return null;
    throw err;
  }
}

function statOrNull(p) {
  try {
    return fs.statSync(p);
  } catch (err) {
    if (err.code === 'ENOENT') return null;
    throw err;
  }
}

// Return the first path component (from root down) that is a symlink, or null.
export function findSymlinkComponent(p) {
  const resolved = path.resolve(p);
  const root = path.parse(resolved).root;
  const parts = resolved.slice(root.length).split(path.sep).filter(Boolean);
  let cur = root;
  for (const part of parts) {
    cur = path.join(cur, part);
    const st = lstatOrNull(cur);
    if (st && st.isSymbolicLink()) return cur;
  }
  return null;
}

export function sameInode(a, b) {
  return Boolean(a && b && a.dev === b.dev && a.ino === b.ino);
}

function insideDir(childReal, dirReal) {
  const rel = path.relative(dirReal, childReal);
  return rel === '' || (!rel.startsWith('..') && !path.isAbsolute(rel));
}

// Trusted single-user store boundary: store path and every component below it
// must be real directories (no symlink), and input must live outside the store.
export function checkPathSafety({ inputPath, storeDir, targets }) {
  const storeSymlink = findSymlinkComponent(storeDir);
  if (storeSymlink) {
    return { ok: false, reason: 'path_alias', message: 'store path contains a symbolic link component; refusing to write' };
  }
  for (const t of targets) {
    const sym = findSymlinkComponent(t);
    if (sym) {
      return { ok: false, reason: 'path_alias', message: 'a write target path contains a symbolic link component; refusing to write' };
    }
  }
  const inputReal = fs.realpathSync(inputPath);
  let storeReal;
  try {
    storeReal = fs.realpathSync(storeDir);
  } catch (err) {
    if (err.code !== 'ENOENT') throw err;
    storeReal = path.resolve(storeDir);
  }
  if (insideDir(inputReal, storeReal)) {
    return { ok: false, reason: 'path_alias', message: 'input file must not be located inside the snapshot store' };
  }
  const inputStat = fs.statSync(inputPath);
  for (const t of targets) {
    const st = statOrNull(t);
    if (st && sameInode(st, inputStat)) {
      return { ok: false, reason: 'path_alias', message: 'a write target is the same inode as the input file (hardlink/path alias); refusing to write' };
    }
  }
  return { ok: true };
}

export function storePaths(storeDir, identity, hashes) {
  return {
    blob: path.join(storeDir, 'blobs', `${hashes.raw_sha256}.bin`),
    record: path.join(storeDir, 'records', `${hashes.prompt_sha256}.json`),
    ref: path.join(storeDir, 'refs', identity.prompt_id, `${identity.prompt_version}.json`),
  };
}

// ---------- lock (P1-3 close-out) ----------
// Lock is one atomically-published file `store/.lock` containing {pid, nonce}.
// - Published via temp file + linkSync (no mkdir/write race window).
// - Missing / unreadable / unrecognised content fails closed: never removed.
// - Dead-pid lock also fails closed (store_locked_stale) with a manual hint.
// - Release removes the lock only when our own nonce still matches.

function pidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch (err) {
    return err.code === 'EPERM';
  }
}

function sleepSync(ms) {
  const sab = new SharedArrayBuffer(4);
  Atomics.wait(new Int32Array(sab), 0, 0, ms);
}

export function ensureDir(p, mode = 0o700) {
  const sym = findSymlinkComponent(p);
  if (sym) throw Object.assign(new Error('symlink in directory path'), { code: 'PATH_ALIAS' });
  fs.mkdirSync(p, { recursive: true, mode });
}

function readLock(lockPath) {
  const st = lstatOrNull(lockPath);
  if (!st) return { exists: false };
  if (!st.isFile() || st.isSymbolicLink()) return { exists: true, ok: false, kind: 'unclear' };
  let data;
  try {
    data = JSON.parse(fs.readFileSync(lockPath, 'utf8'));
  } catch {
    return { exists: true, ok: false, kind: 'unclear' };
  }
  if (!data || typeof data !== 'object' || !Number.isInteger(data.pid) || typeof data.nonce !== 'string' || data.nonce.length === 0) {
    return { exists: true, ok: false, kind: 'unclear' };
  }
  return { exists: true, ok: true, pid: data.pid, nonce: data.nonce };
}

// Only unlink a temporary file this invocation actually created.
function withExclusiveTemp(tmp, data, fn) {
  let owned = false;
  try {
    const fd = fs.openSync(tmp, 'wx', 0o600);
    owned = true;
    try {
      fs.writeFileSync(fd, data);
    } finally {
      fs.closeSync(fd);
    }
    return fn();
  } finally {
    if (owned) fs.unlinkSync(tmp);
  }
}

export function acquireLock(storeDir, { timeoutMs = 3000 } = {}) {
  const lockPath = path.join(storeDir, '.lock');
  const nonce = randomBytes(16).toString('hex');
  const tmp = path.join(storeDir, `.lock-tmp-${process.pid}-${nonce.slice(0, 8)}`);
  const deadline = Date.now() + timeoutMs;
  let published = false;
  try {
    return withExclusiveTemp(tmp, JSON.stringify({ pid: process.pid, nonce }), () => {
    for (;;) {
      try {
        fs.linkSync(tmp, lockPath);
        published = true;
        return { ok: true, lockPath, nonce };
      } catch (err) {
        if (err.code !== 'EEXIST') throw err;
      }
      const cur = readLock(lockPath);
      if (!cur.exists) continue;
      if (!cur.ok) {
        // Unclear lock content: fail closed, never delete.
        return {
          ok: false,
          reason: 'store_locked',
          message: 'snapshot store lock exists but is not a recognised lock file; refusing to write (manual inspection required)',
        };
      }
      if (!pidAlive(cur.pid)) {
        return {
          ok: false,
          reason: 'store_locked',
          message: 'snapshot store has a stale lock from a dead process; refusing to write (manual removal of store/.lock required)',
        };
      }
      if (Date.now() > deadline) {
        return { ok: false, reason: 'store_locked', message: 'snapshot store is locked by another writer; retry later' };
      }
      sleepSync(25);
    }
    });
  } catch (err) {
    // If the link succeeded but temporary cleanup failed, release only our lock.
    if (published) releaseLock({ lockPath, nonce });
    throw err;
  }
}

export function releaseLock(lock) {
  if (!lock || !lock.lockPath || !lock.nonce) return { released: false };
  const cur = readLock(lock.lockPath);
  if (!cur.exists) return { released: false };
  if (!cur.ok || cur.nonce !== lock.nonce) return { released: false };
  try {
    fs.unlinkSync(lock.lockPath);
    return { released: true };
  } catch {
    return { released: false };
  }
}

// Publish a file at target without ever overwriting: write temp (wx, 0600),
// then hard-link temp -> target (atomic, fails EEXIST), then unlink temp.
export function publishExclusive(target, data, inputStat) {
  const dir = path.dirname(target);
  ensureDir(dir);
  const tmp = path.join(dir, `.tmp-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`);
  return withExclusiveTemp(tmp, data, () => {
    const st = statOrNull(target);
    if (st && sameInode(st, inputStat)) {
      throw Object.assign(new Error('target aliases input inode'), { code: 'PATH_ALIAS' });
    }
    try {
      fs.linkSync(tmp, target);
    } catch (err) {
      if (err.code === 'EEXIST') return { created: false };
      throw err;
    }
    return { created: true };
  });
}

function verifyExistingBlob(blobPath, expectedRawSha) {
  const st = statOrNull(blobPath);
  if (!st) return { ok: false, reason: 'store_corrupt', message: 'blob is missing for an existing ref/record' };
  if (!st.isFile()) return { ok: false, reason: 'store_corrupt', message: 'blob path is not a regular file' };
  const bytes = fs.readFileSync(blobPath);
  if (sha256Hex(bytes) !== expectedRawSha) {
    return { ok: false, reason: 'store_corrupt', message: 'existing blob content does not match its content address' };
  }
  return { ok: true };
}

function verifyExistingRecord(recordPath, expected) {
  const st = statOrNull(recordPath);
  if (!st) return { ok: false, reason: 'store_corrupt', message: 'record is missing for an existing ref' };
  if (!st.isFile()) return { ok: false, reason: 'store_corrupt', message: 'record path is not a regular file' };
  const recordText = fs.readFileSync(recordPath, 'utf8');
  let rec;
  try {
    rec = JSON.parse(recordText);
  } catch {
    return { ok: false, reason: 'store_corrupt', message: 'existing record is not valid JSON' };
  }
  if (canonicalJson(rec) !== canonicalJson(expected)) {
    return { ok: false, reason: 'store_corrupt', message: 'existing record content does not match the expected deterministic record' };
  }
  return { ok: true };
}

function buildRecord(result) {
  const { identity, hashes, issues, summary, metadata } = result;
  return {
    contract_version: CONTRACT_VERSION,
    prompt_id: identity.prompt_id,
    prompt_version: identity.prompt_version,
    model: identity.model,
    model_profile: identity.model_profile,
    metadata,
    hashes: {
      prompt_sha256: hashes.prompt_sha256,
      raw_sha256: hashes.raw_sha256,
      git_blob_sha1: hashes.git_blob_sha1,
      body_sha256: hashes.body_sha256,
    },
    issues,
    summary,
    semantic_label: null,
  };
}

function buildRef(result) {
  const { identity, hashes } = result;
  return {
    contract_version: CONTRACT_VERSION,
    prompt_id: identity.prompt_id,
    prompt_version: identity.prompt_version,
    raw_sha256: hashes.raw_sha256,
    prompt_sha256: hashes.prompt_sha256,
    git_blob_sha1: hashes.git_blob_sha1,
    body_sha256: hashes.body_sha256,
    model: identity.model,
    model_profile: identity.model_profile,
  };
}

function readRef(refPath) {
  const st = statOrNull(refPath);
  if (!st) return { exists: false };
  if (!st.isFile()) return { exists: true, ok: false, reason: 'store_corrupt', message: 'ref path is not a regular file' };
  const refText = fs.readFileSync(refPath, 'utf8');
  try {
    return { exists: true, ok: true, ref: JSON.parse(refText) };
  } catch {
    return { exists: true, ok: false, reason: 'store_corrupt', message: 'existing ref is not valid JSON' };
  }
}

// Compare an existing ref against the full expected ref object.
// Returns 'same' | 'conflict' | 'corrupt'.
function compareRef(existing, expected) {
  if (!existing || typeof existing !== 'object' || Array.isArray(existing)) return 'corrupt';
  const sameCore = existing.prompt_id === expected.prompt_id
    && existing.prompt_version === expected.prompt_version
    && existing.raw_sha256 === expected.raw_sha256
    && existing.prompt_sha256 === expected.prompt_sha256;
  if (!sameCore) return 'conflict';
  // Core identity matches: every other expected field must match too, otherwise corrupt.
  return canonicalJson(existing) === canonicalJson(expected) ? 'same' : 'corrupt';
}

// Save under an acquired lock. Caller must hold the lock.
export function saveSnapshot({ evalResult, storeDir, inputPath }) {
  const { identity, hashes, rawBytes } = evalResult;
  const paths = storePaths(storeDir, identity, hashes);
  const inputStat = fs.statSync(inputPath);
  const expectedRef = buildRef(evalResult);
  const expectedRecord = buildRecord(evalResult);

  // P1-2: bind both identities (raw bytes + canonical prompt hash) and the full ref.
  const existingRef = readRef(paths.ref);
  if (existingRef.exists) {
    if (!existingRef.ok) return { ok: false, rejection: existingRef };
    const cmp = compareRef(existingRef.ref, expectedRef);
    if (cmp === 'conflict') {
      return {
        ok: false,
        rejection: {
          reason: 'version_conflict',
          message: 'this prompt_id@prompt_version already exists with different content; immutable snapshots cannot be overwritten',
        },
      };
    }
    if (cmp === 'corrupt') {
      return {
        ok: false,
        rejection: { reason: 'store_corrupt', message: 'existing ref does not match the expected ref fields; refusing to report success' },
      };
    }
    // Idempotent path: verify ref/record/blob integrity before reporting success.
    const blobOk = verifyExistingBlob(paths.blob, hashes.raw_sha256);
    if (!blobOk.ok) return { ok: false, rejection: blobOk };
    const recOk = verifyExistingRecord(paths.record, expectedRecord);
    if (!recOk.ok) return { ok: false, rejection: recOk };
    return { ok: true, idempotent: true, paths };
  }

  // Immutable content-addressed blob.
  const blobPublish = publishExclusive(paths.blob, rawBytes, inputStat);
  if (!blobPublish.created) {
    const blobOk = verifyExistingBlob(paths.blob, hashes.raw_sha256);
    if (!blobOk.ok) return { ok: false, rejection: blobOk };
  }

  // Deterministic record (no timestamps, no absolute paths).
  const recordPublish = publishExclusive(paths.record, JSON.stringify(expectedRecord, null, 2) + '\n', inputStat);
  if (!recordPublish.created) {
    const recOk = verifyExistingRecord(paths.record, expectedRecord);
    if (!recOk.ok) return { ok: false, rejection: recOk };
  }

  // Exclusive ref publication: never overwrite an existing ref.
  const refPublish = publishExclusive(paths.ref, JSON.stringify(expectedRef, null, 2) + '\n', inputStat);
  if (!refPublish.created) {
    const re = readRef(paths.ref);
    if (!re.exists) {
      return { ok: false, rejection: { reason: 'store_corrupt', message: 'ref disappeared during publication' } };
    }
    if (!re.ok) return { ok: false, rejection: re };
    const cmp = compareRef(re.ref, expectedRef);
    if (cmp === 'same') return { ok: true, idempotent: true, paths };
    if (cmp === 'conflict') {
      return {
        ok: false,
        rejection: { reason: 'version_conflict', message: 'this prompt_id@prompt_version was published concurrently with different content' },
      };
    }
    return { ok: false, rejection: { reason: 'store_corrupt', message: 'concurrently published ref does not match the expected ref fields' } };
  }

  return { ok: true, idempotent: false, paths };
}
