#!/usr/bin/env node
// M04-P01 v0.1.2 CLI: immutable prompt snapshot save + deterministic structure check.
// Usage: m04-snapshot.mjs --input <file.md> --store <dir>
// Exit codes:
//   0 = saved/idempotent, no error-level issues (warnings allowed)
//   1 = saved/idempotent, has error-level non-security issues (e.g. CRLF, template, model alias)
//   2 = refused: usage/input/path/store rejection, OR security issue detected (credential/connection string);
//       nothing is written for security refusals; stdout empty, stderr single-line JSON with redacted issues.

import fs from 'node:fs';
import path from 'node:path';
import {
  CONTRACT_VERSION,
  evaluate,
  saveSnapshot,
  checkPathSafety,
  acquireLock,
  releaseLock,
  ensureDir,
  sha256Hex,
} from '../lib/snapshot.mjs';

function emitRejection(reason, message, extra = {}) {
  const payload = {
    contract_version: CONTRACT_VERSION,
    status: 'REJECTED',
    reason,
    message,
    ...extra,
    semantic_label: null,
  };
  process.stderr.write(JSON.stringify(payload) + '\n');
  process.exit(2);
}

function parseArgs(argv) {
  const args = argv.slice(2);
  if (args.length !== 4) return null;
  const out = {};
  for (let i = 0; i < args.length; i += 2) {
    const k = args[i];
    const v = args[i + 1];
    if (k === '--input') out.input = v;
    else if (k === '--store') out.store = v;
    else return null;
    if (typeof v !== 'string' || v === '' || v.startsWith('--')) return null;
  }
  if (!out.input || !out.store) return null;
  return out;
}

function main() {
  const opts = parseArgs(process.argv);
  if (!opts) emitRejection('usage', 'expected exactly: --input <file.md> --store <dir>');

  const inputPath = path.resolve(opts.input);
  const storeDir = path.resolve(opts.store);

  let inputStat;
  try {
    inputStat = fs.statSync(inputPath);
  } catch (err) {
    if (err.code !== 'ENOENT') throw err;
    emitRejection('input_missing', 'input file does not exist or is not readable');
  }
  if (!inputStat.isFile()) emitRejection('input_invalid', 'input path is not a regular file');

  const storeStat = (() => {
    try {
      return fs.statSync(storeDir);
    } catch (err) {
      if (err.code !== 'ENOENT') throw err;
      return null;
    }
  })();
  if (storeStat && !storeStat.isDirectory()) emitRejection('store_invalid', 'store path exists and is not a directory');

  const buf = fs.readFileSync(inputPath);
  const inputShaBefore = sha256Hex(buf);

  const result = evaluate(buf);
  if (!result.ok) emitRejection(result.rejection.reason, result.rejection.message);

  // P1-1: any credential/connection-string hit refuses the save entirely.
  // Nothing is written to the store; only redacted issue metadata is reported.
  if (result.securityIssues.length > 0) {
    // Fixed fields only: rule_id / line / column / fixed placeholder evidence.
    // No input-derived string or parser detail is ever echoed.
    const redactedIssues = result.issues.map((i) => ({
      rule_id: i.rule_id,
      severity: i.severity,
      line: i.line,
      column: i.column,
      evidence: i.evidence,
      message: i.message,
    }));
    emitRejection(
      'security_rejected',
      'hardcoded credential or credential-bearing connection string detected; snapshot save is refused and nothing was written',
      {
        issues: redactedIssues,
        summary: {
          total: result.issues.length,
          errors: result.summary.errors,
          warnings: result.summary.warnings,
          unknown: 0,
        },
      },
    );
  }

  // P1-4: trusted single-user store boundary; reject symlink components and aliases.
  const preSafety = checkPathSafety({
    inputPath,
    storeDir,
    targets: [
      path.join(storeDir, 'blobs', `${result.hashes.raw_sha256}.bin`),
      path.join(storeDir, 'records', `${result.hashes.prompt_sha256}.json`),
      path.join(storeDir, 'refs', result.identity.prompt_id, `${result.identity.prompt_version}.json`),
    ],
  });
  if (!preSafety.ok) emitRejection(preSafety.reason, preSafety.message);

  // Create store with restrictive mode before locking.
  try {
    ensureDir(storeDir, 0o700);
  } catch (err) {
    if (err.code === 'PATH_ALIAS') emitRejection('path_alias', 'could not create store directory safely');
    throw err;
  }
  try {
    fs.chmodSync(storeDir, 0o700);
  } catch (err) {
    // Preserve existing Windows best-effort permission semantics.
    if (process.platform !== 'win32') throw err;
  }

  const lock = acquireLock(storeDir);
  if (!lock.ok) emitRejection(lock.reason, lock.message);

  let saved;
  try {
    saved = saveSnapshot({ evalResult: result, storeDir, inputPath });
  } finally {
    if (!releaseLock(lock).released) throw Object.assign(new Error('lock release failed'), { code: 'LOCK_RELEASE_FAILED' });
  }
  if (!saved.ok) emitRejection(saved.rejection.reason, saved.rejection.message);

  const inputShaAfter = sha256Hex(fs.readFileSync(inputPath));
  if (inputShaAfter !== inputShaBefore) {
    emitRejection('input_mutated', 'input file changed during the run; refusing to report success');
  }

  const out = {
    contract_version: CONTRACT_VERSION,
    status: 'OK',
    idempotent: saved.idempotent,
    prompt_id: result.identity.prompt_id,
    prompt_version: result.identity.prompt_version,
    model: result.identity.model,
    model_profile: result.identity.model_profile,
    hashes: result.hashes,
    issues: result.issues,
    summary: {
      total: result.issues.length,
      errors: result.summary.errors,
      warnings: result.summary.warnings,
      unknown: 0,
    },
    input_sha256_before: inputShaBefore,
    input_sha256_after: inputShaAfter,
    semantic_label: null,
  };
  process.stdout.write(JSON.stringify(out, null, 2) + '\n');
  process.exitCode = result.summary.errors > 0 ? 1 : 0;
}

try {
  main();
} catch {
  // Never relay filesystem exception text, stack, paths, or input-derived values.
  emitRejection('io_error', 'filesystem operation or cleanup failed; inspect the store safely before retrying');
}
