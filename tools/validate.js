#!/usr/bin/env node
/*
 * validate.js – check a geomforms1 submission CSV before you submit it.
 *
 * Two shells, one core (DEVELOPMENT_PLAN.md §18.1):
 *
 *   Command line (Node.js >= 16, no dependencies):
 *     node validate.js <submission.csv> [--sample sample_submission.csv] [--rows N]
 *   Browser (the check page loads this file and calls the core):
 *     CompeteValidator.validateText(text, { fileName, expectedIds })
 *
 * The core is pure: it takes text, returns { errors, warnings, idsChecked }, and touches
 * neither the file system nor the console. Everything that reads files, paints colours or
 * sets an exit code lives in the Node shell at the bottom and never runs in a browser.
 *
 * Why one file: validate.js and geomforms1/evaluate.py are already two definitions of
 * "valid", held against each other by tests/test_parity.py. A separate browser copy would
 * be a third one (DEVELOPMENT_PLAN.md §13.6), so the browser calls this very code.
 *
 * If --sample is given (or a sample_submission.csv is found next to your file,
 * in the current directory, or in ../geomforms1/data/ relative to this script),
 * your ids are compared against the sample's ids. Otherwise only the row count
 * is checked against EXPECTED_ROWS (or --rows).
 *
 * Exit code 0 = valid, 1 = invalid, 2 = wrong usage.
 */
'use strict';

const EXPECTED_ROWS = 4000;
const CLASSES = ['triangle', 'square'];
const ALIASES = { 0: 'triangle', 1: 'square' };
const NULLISH = new Set(['', 'nan', 'null', 'none', 'na', 'n/a', 'undefined']);
const MAX_EXAMPLES = 5;

// ============================================================ core (pure)

function examples(list) {
  const shown = list.slice(0, MAX_EXAMPLES).join(', ');
  return list.length > MAX_EXAMPLES ? `${shown}, … (${list.length} total)` : shown;
}

/** Last path segment, without needing node:path. */
function baseName(name) {
  const cut = String(name).split(/[\\/]/);
  return cut[cut.length - 1];
}

/** Minimal RFC-4180-ish line parser (quotes, escaped quotes). */
function parseLine(line, delim = ',') {
  const out = [];
  let cur = '';
  let inQ = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (inQ) {
      if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
      else if (ch === '"') inQ = false;
      else cur += ch;
    } else if (ch === '"') inQ = true;
    else if (ch === delim) { out.push(cur); cur = ''; }
    else cur += ch;
  }
  out.push(cur);
  return out;
}

/** CSV text -> lines, BOM removed, trailing blank lines dropped. */
function splitLines(text) {
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1); // BOM (Excel)
  const lines = text.split(/\r?\n/);
  while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
  return lines;
}

/** The id column of a sample submission, in file order. Throws if there is none. */
function idsFromText(text) {
  const lines = splitLines(text);
  const header = parseLine(lines[0]).map((h) => h.trim().toLowerCase());
  const idx = header.indexOf('id');
  if (idx < 0) throw new Error('sample file has no "id" column');
  return lines.slice(1).map((l) => parseLine(l)[idx].trim());
}

/**
 * Check one submission.
 *
 * text         the file's contents
 * opts.fileName    optional, only for the ".csv" warning
 * opts.expectedIds optional array of test ids; without it only the row count is checked
 * opts.rows        optional row count to use when expectedIds is absent
 * opts.sampleName  optional, names the file the ids came from in one message
 * opts.readError   the shell could not read the file: report it after the name check and stop
 * opts.sampleError the shell could not read the sample: report it instead of the id check
 *
 * Returns fresh arrays on every call: the browser validates more than once per page.
 */
function validateText(text, opts) {
  opts = opts || {};
  const errors = [];
  const warnings = [];
  const error = (msg, hint) => { errors.push({ msg, hint }); };
  const warn = (msg, hint) => { warnings.push({ msg, hint }); };
  const done = (idsChecked) => ({ errors, warnings, idsChecked: !!idsChecked });

  // 1. name
  if (opts.fileName && !/\.csv$/i.test(opts.fileName)) {
    warn(`File does not end in .csv: ${baseName(opts.fileName)}`, 'The submission must be named <yourname>.csv.');
  }

  if (opts.readError) {
    error(opts.readError);
    return done(false);
  }

  const lines = splitLines(text);
  if (lines.length === 0) {
    error('File is empty.');
    return done(false);
  }

  // 2. header
  const rawHeader = lines[0];
  if (!rawHeader.includes(',') && rawHeader.includes(';')) {
    error('The file uses ";" as separator instead of ",".',
      'Excel with a German locale does this. Export with pandas: df.to_csv("name.csv", index=False)');
    return done(false);
  }
  if (!rawHeader.includes(',') && rawHeader.includes('\t')) {
    error('The file is tab-separated, not comma-separated.', 'Use df.to_csv("name.csv", index=False).');
    return done(false);
  }
  const header = parseLine(rawHeader).map((h) => h.trim().toLowerCase());
  const idIdx = header.indexOf('id');
  const labelIdx = header.indexOf('label');
  if (idIdx < 0 || labelIdx < 0) {
    const miss = ['id', 'label'].filter((c) => !header.includes(c)).join(', ');
    let hint = 'The first line must be exactly: id,label';
    if (header.length && /^\d/.test(header[0])) hint += '  (your file seems to have no header line at all)';
    error(`Missing column(s): ${miss}. Found header: ${rawHeader}`, hint);
    return done(false);
  }
  const extra = header.filter((h) => h !== 'id' && h !== 'label');
  if (extra.length) {
    const indexCol = extra.some((h) => h === '' || h.startsWith('unnamed'));
    warn(`Extra column(s) will be ignored: ${extra.map((h) => h || '(empty)').join(', ')}`,
      indexCol ? 'Looks like the pandas index was written. Use df.to_csv(..., index=False).' : undefined);
  }
  if (header[0] !== 'id' || header[1] !== 'label' || rawHeader.trim() !== rawHeader.trim().toLowerCase()) {
    warn(`Header is "${rawHeader}" – the recommended form is exactly "id,label".`);
  }

  // 3. rows
  const rows = lines.slice(1);
  const seen = new Map();
  const nullIds = [], nullLabels = [], badLabels = [], floatLabels = [], dupIds = [], badWidth = [];
  const forms = new Set();

  rows.forEach((line, i) => {
    const lineNo = i + 2;
    const f = parseLine(line);
    if (f.length !== header.length) { badWidth.push(`line ${lineNo}`); }
    const id = (f[idIdx] ?? '').trim();
    const rawLabel = (f[labelIdx] ?? '').trim();
    const label = rawLabel.toLowerCase();

    if (NULLISH.has(id.toLowerCase())) nullIds.push(`line ${lineNo}`);
    else if (seen.has(id)) dupIds.push(`${id} (lines ${seen.get(id)} & ${lineNo})`);
    else seen.set(id, lineNo);

    if (NULLISH.has(label)) nullLabels.push(`line ${lineNo}`);
    else if (CLASSES.includes(label)) forms.add('name');
    // Own keys only: `label in ALIASES` is also true for "constructor" and "__proto__".
    else if (Object.prototype.hasOwnProperty.call(ALIASES, label)) forms.add('number');
    else if (/^[01]\.0+$/.test(label)) floatLabels.push(`line ${lineNo} ("${rawLabel}")`);
    else badLabels.push(`line ${lineNo} ("${rawLabel}")`);
  });

  if (badWidth.length) error(`Wrong number of fields in ${badWidth.length} row(s): ${examples(badWidth)}`, 'Every row needs the same columns as the header.');
  if (nullIds.length) error(`Empty/NaN id in ${nullIds.length} row(s): ${examples(nullIds)}`);
  if (dupIds.length) error(`Duplicate id(s): ${examples(dupIds)}`, 'Each test id must appear exactly once.');
  if (nullLabels.length) error(`Empty/NaN label in ${nullLabels.length} row(s): ${examples(nullLabels)}`, 'Every image needs a prediction. Check for NaN in your predictions.');
  if (floatLabels.length) error(`Labels written as floats in ${floatLabels.length} row(s): ${examples(floatLabels)}`, 'Write integers: df["label"] = df["label"].astype(int)');
  if (badLabels.length) error(`Invalid label(s) in ${badLabels.length} row(s): ${examples(badLabels)}`, `Allowed: ${CLASSES.join(', ')} (or 0 = triangle, 1 = square).`);
  if (forms.size > 1) warn('Labels mix names (triangle/square) and numbers (0/1).', 'This is accepted, but probably not intended.');

  // 4. ids / row count
  if (opts.sampleError) {
    error(opts.sampleError);
    return done(false);
  }
  if (opts.expectedIds) {
    const expected = opts.expectedIds;
    const expSet = new Set(expected);
    const missing = expected.filter((id) => !seen.has(id));
    const unknown = [...seen.keys()].filter((id) => !expSet.has(id));
    const against = opts.sampleName ? ` (like ${baseName(opts.sampleName)})` : '';
    if (rows.length !== expected.length) error(`Expected ${expected.length} data rows${against}, found ${rows.length}.`);
    if (missing.length) error(`Missing id(s): ${examples(missing)}`, 'Predict every image of the test set.');
    if (unknown.length) {
      const hint = unknown.some((id) => /^\d+\.0+$/.test(id)) ? 'ids look like floats ("1.0"); write them as integers.' : 'Use the ids from sample_submission.csv.';
      error(`Unknown id(s) not in the test set: ${examples(unknown)}`, hint);
    }
    return done(true);
  }
  const n = opts.rows || EXPECTED_ROWS;
  if (rows.length !== n) error(`Expected ${n} data rows, found ${rows.length}.`, 'Pass --sample sample_submission.csv for a precise id check.');
  return done(false);
}

const CORE = { validateText, idsFromText, splitLines, parseLine, EXPECTED_ROWS, CLASSES };

// ============================================================ shells

const isNode = typeof process !== 'undefined' && !!(process.versions && process.versions.node);

if (typeof module !== 'undefined' && module.exports) module.exports = CORE;
if (typeof window !== 'undefined') window.CompeteValidator = CORE;

// ------------------------------------------------- command line (Node only)

function runCli(argv) {
  const fs = require('fs');
  const path = require('path');

  const useColor = process.stdout.isTTY && !process.env.NO_COLOR;
  const paint = (code) => (s) => (useColor ? `\x1b[${code}m${s}\x1b[0m` : s);
  const red = paint('31;1');
  const green = paint('32;1');
  const yellow = paint('33;1');
  const dim = paint('2');

  function parseArgs(args) {
    const opts = { file: null, sample: null, rows: null };
    for (let i = 0; i < args.length; i++) {
      const a = args[i];
      if (a === '--sample') opts.sample = args[++i];
      else if (a === '--rows') opts.rows = Number(args[++i]);
      else if (a === '-h' || a === '--help') opts.help = true;
      else if (!opts.file) opts.file = a;
      else { console.error(red('[ERROR]') + ` unexpected argument: ${a}`); process.exit(2); }
    }
    return opts;
  }

  function findSample(file) {
    const candidates = [
      path.join(path.dirname(file), 'sample_submission.csv'),
      path.join(process.cwd(), 'sample_submission.csv'),
      path.join(__dirname, '..', 'geomforms1', 'data', 'sample_submission.csv'),
    ];
    return candidates.find((p) => fs.existsSync(p) && path.resolve(p) !== path.resolve(file)) || null;
  }

  const opts = parseArgs(argv);
  if (opts.help || !opts.file) {
    console.log('Usage: node validate.js <submission.csv> [--sample sample_submission.csv] [--rows N]');
    process.exit(opts.help ? 0 : 2);
  }

  const file = opts.file;
  let result = null;
  let samplePath = null;

  // The two checks that happen before anything is read, and report nothing else.
  if (!fs.existsSync(file)) {
    result = { errors: [{ msg: `File not found: ${file}`, hint: 'Check the path and file name.' }], warnings: [], idsChecked: false };
  } else if (!fs.statSync(file).isFile()) {
    result = { errors: [{ msg: `Not a regular file: ${file}` }], warnings: [], idsChecked: false };
  } else {
    let text = '';
    let readError = null;
    try { text = fs.readFileSync(file, 'utf8'); }
    catch (e) { readError = `Cannot read file: ${e.message}`; }

    samplePath = opts.sample || (opts.rows ? null : findSample(file));
    let expectedIds = null;
    let sampleError = null;
    if (samplePath && !readError) {
      try { expectedIds = idsFromText(fs.readFileSync(samplePath, 'utf8')); }
      catch (e) { sampleError = `Cannot read sample file: ${e.message}: ${samplePath}`; }
    }
    result = validateText(text, {
      fileName: file, expectedIds, rows: opts.rows, sampleName: samplePath, readError, sampleError,
    });
  }

  for (const w of result.warnings) {
    console.log(`${yellow('[WARNING]')} ${w.msg}`);
    if (w.hint) console.log(dim(`          hint: ${w.hint}`));
  }
  for (const e of result.errors) {
    console.log(`${red('[ERROR]')} ${e.msg}`);
    if (e.hint) console.log(dim(`        hint: ${e.hint}`));
  }
  if (result.errors.length) {
    console.log(red(`\n✗ ${baseName(file)} is NOT a valid submission (${result.errors.length} error(s)).`));
    process.exit(1);
  }
  const against = result.idsChecked
    ? ` (ids checked against ${baseName(samplePath)})`
    : ' (row count only; use --sample for an id check)';
  console.log(`${green('[SUCCESS]')} ${baseName(file)} is a valid submission${against}.`);
  process.exit(0);
}

// Only when this file was started as a program, never on import and never in a browser.
if (isNode && typeof require !== 'undefined' && typeof module !== 'undefined' && require.main === module) {
  runCli(process.argv.slice(2));
}
