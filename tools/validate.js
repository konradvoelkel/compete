#!/usr/bin/env node
/*
 * validate.js – check a geomforms1 submission CSV before you submit it.
 *
 * Usage:
 *   node validate.js <submission.csv> [--sample sample_submission.csv] [--rows N]
 *
 * If --sample is given (or a sample_submission.csv is found next to your file,
 * in the current directory, or in ../geomforms1/data/ relative to this script),
 * your ids are compared against the sample's ids. Otherwise only the row count
 * is checked against EXPECTED_ROWS (or --rows).
 *
 * No dependencies; requires Node.js >= 16. Exit code 0 = valid, 1 = invalid.
 */
'use strict';

const fs = require('fs');
const path = require('path');

const EXPECTED_ROWS = 200;
const CLASSES = ['triangle', 'square'];
const ALIASES = { 0: 'triangle', 1: 'square' };
const NULLISH = new Set(['', 'nan', 'null', 'none', 'na', 'n/a', 'undefined']);
const MAX_EXAMPLES = 5;

// ---------------------------------------------------------------- output

const useColor = process.stdout.isTTY && !process.env.NO_COLOR;
const paint = (code) => (s) => (useColor ? `\x1b[${code}m${s}\x1b[0m` : s);
const red = paint('31;1');
const green = paint('32;1');
const yellow = paint('33;1');
const dim = paint('2');

const errors = [];
const warnings = [];
const error = (msg, hint) => errors.push({ msg, hint });
const warn = (msg, hint) => warnings.push({ msg, hint });

function examples(list) {
  const shown = list.slice(0, MAX_EXAMPLES).join(', ');
  return list.length > MAX_EXAMPLES ? `${shown}, … (${list.length} total)` : shown;
}

// ---------------------------------------------------------------- CSV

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

function readCsv(file) {
  let text = fs.readFileSync(file, 'utf8');
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1); // BOM (Excel)
  const lines = text.split(/\r?\n/);
  while (lines.length && lines[lines.length - 1].trim() === '') lines.pop();
  return lines;
}

function parseArgs(argv) {
  const opts = { file: null, sample: null, rows: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--sample') opts.sample = argv[++i];
    else if (a === '--rows') opts.rows = Number(argv[++i]);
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

function sampleIds(samplePath) {
  const lines = readCsv(samplePath);
  const header = parseLine(lines[0]).map((h) => h.trim().toLowerCase());
  const idx = header.indexOf('id');
  if (idx < 0) throw new Error(`sample file has no "id" column: ${samplePath}`);
  return lines.slice(1).map((l) => parseLine(l)[idx].trim());
}

// ---------------------------------------------------------------- checks

function validate(opts) {
  const file = opts.file;

  // 1. file exists and is readable
  if (!fs.existsSync(file)) return error(`File not found: ${file}`, 'Check the path and file name.');
  if (!fs.statSync(file).isFile()) return error(`Not a regular file: ${file}`);
  if (path.extname(file).toLowerCase() !== '.csv') warn(`File does not end in .csv: ${path.basename(file)}`, 'The submission must be named <yourname>.csv.');

  let lines;
  try { lines = readCsv(file); }
  catch (e) { return error(`Cannot read file: ${e.message}`); }
  if (lines.length === 0) return error('File is empty.');

  // 2. header
  const rawHeader = lines[0];
  if (!rawHeader.includes(',') && rawHeader.includes(';')) {
    return error('The file uses ";" as separator instead of ",".',
      'Excel with a German locale does this. Export with pandas: df.to_csv("name.csv", index=False)');
  }
  if (!rawHeader.includes(',') && rawHeader.includes('\t')) {
    return error('The file is tab-separated, not comma-separated.', 'Use df.to_csv("name.csv", index=False).');
  }
  const header = parseLine(rawHeader).map((h) => h.trim().toLowerCase());
  const idIdx = header.indexOf('id');
  const labelIdx = header.indexOf('label');
  if (idIdx < 0 || labelIdx < 0) {
    const miss = ['id', 'label'].filter((c) => !header.includes(c)).join(', ');
    let hint = 'The first line must be exactly: id,label';
    if (header.length && /^\d/.test(header[0])) hint += '  (your file seems to have no header line at all)';
    return error(`Missing column(s): ${miss}. Found header: ${rawHeader}`, hint);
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
  const samplePath = opts.sample || (opts.rows ? null : findSample(file));
  if (samplePath) {
    let expected;
    try { expected = sampleIds(samplePath); }
    catch (e) { return error(`Cannot read sample file: ${e.message}`); }
    const expSet = new Set(expected);
    const missing = expected.filter((id) => !seen.has(id));
    const unknown = [...seen.keys()].filter((id) => !expSet.has(id));
    if (rows.length !== expected.length) error(`Expected ${expected.length} data rows (like ${path.basename(samplePath)}), found ${rows.length}.`);
    if (missing.length) error(`Missing id(s): ${examples(missing)}`, 'Predict every image of the test set.');
    if (unknown.length) {
      const hint = unknown.some((id) => /^\d+\.0+$/.test(id)) ? 'ids look like floats ("1.0"); write them as integers.' : 'Use the ids from sample_submission.csv.';
      error(`Unknown id(s) not in the test set: ${examples(unknown)}`, hint);
    }
    return samplePath;
  }
  const n = opts.rows || EXPECTED_ROWS;
  if (rows.length !== n) error(`Expected ${n} data rows, found ${rows.length}.`, 'Pass --sample sample_submission.csv for a precise id check.');
  return null;
}

// ---------------------------------------------------------------- main

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.help || !opts.file) {
    console.log('Usage: node validate.js <submission.csv> [--sample sample_submission.csv] [--rows N]');
    process.exit(opts.help ? 0 : 2);
  }

  const samplePath = validate(opts);

  for (const w of warnings) {
    console.log(`${yellow('[WARNING]')} ${w.msg}`);
    if (w.hint) console.log(dim(`          hint: ${w.hint}`));
  }
  for (const e of errors) {
    console.log(`${red('[ERROR]')} ${e.msg}`);
    if (e.hint) console.log(dim(`        hint: ${e.hint}`));
  }
  if (errors.length) {
    console.log(red(`\n✗ ${path.basename(opts.file)} is NOT a valid submission (${errors.length} error(s)).`));
    process.exit(1);
  }
  const against = samplePath ? ` (ids checked against ${path.basename(samplePath)})` : ' (row count only; use --sample for an id check)';
  console.log(`${green('[SUCCESS]')} ${path.basename(opts.file)} is a valid submission${against}.`);
  process.exit(0);
}

main();
