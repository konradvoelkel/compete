#!/usr/bin/env node
/*
 * validate.js – check a submission file before you submit it.
 *
 * The contract of a submission file (the same words as on the competition's page):
 *
 *   - a text file in UTF-8, no byte order mark, lines ending with LF or CRLF;
 *   - the first line is exactly the header: index,class
 *   - then exactly one line for each test case: its index, a comma, the prediction,
 *     and nothing else: no spaces, no quotes, no further column, no blank line;
 *   - index is a whole number from 0 to rows - 1, each exactly once, in any order;
 *   - class is a whole number from 0 to k - 1 (binary: 0 or 1). In a regression the
 *     column is called target and holds a decimal number that is finite as a float32;
 *   - a whole number is digits only: no sign, no leading zero, no decimal point.
 *
 * Nothing is corrected silently: a file that deviates is not valid.
 *
 * Two shells, one core (DEVELOPMENT_PLAN.md §18.1):
 *
 *   Command line (Node.js >= 16, no dependencies):
 *     node validate.js <submission.csv> [--competition NAME]
 *     node validate.js <submission.csv> --rows N (--classes K | --regression)
 *   The second form names the contract itself: what the check page of every competition
 *   prints, also of one that is not in CONTRACTS (made on the moderation page, §43.7).
 *   Browser (the check page loads this file and calls the core):
 *     CompeteValidator.validateBytes(bytes, contract, { fileName })
 *
 * The core is pure: it takes the bytes of a file and a contract, returns
 * { errors, warnings }, and touches neither the file system nor the console. Everything
 * that reads files, paints colours or sets an exit code lives in the Node shell at the
 * bottom and never runs in a browser.
 *
 * This file and tools/contract.py are two writings of the same rules. tests/test_parity.py
 * holds them against each other: for every case both must name the same problems, by key
 * and by count (DEVELOPMENT_PLAN.md §25).
 *
 * Exit code 0 = valid, 1 = invalid, 2 = wrong usage.
 */
'use strict';

// The contract of each competition: how many test cases, the name of the second column, and
// the number of classes (0 for a regression). The check page passes its own from the build;
// the command line reads this table, and a test holds it against the competitions' own.
const CONTRACTS = {
  geomforms1: { rows: 4000, column: 'class', classes: 2 },
};

const WHOLE = /^(0|[1-9][0-9]*)$/;
const DECIMAL = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?$/;
// A whole number with more digits is not read as a number at all (as in tools/contract.py).
const DIGITS_MAX = 9;
const MAX_SHOWN = 40;

// ============================================================ core (pure)

/** Last path segment, without needing node:path. */
function baseName(name) {
  const cut = String(name).split(/[\\/]/);
  return cut[cut.length - 1];
}

/** A line as it is quoted in a message: whole if short, cut if long. */
function shown(line) {
  return line.length > MAX_SHOWN ? `${line.slice(0, MAX_SHOWN)}…` : line;
}

function wholeBelow(text, limit) {
  return WHOLE.test(text) && text.length <= DIGITS_MAX && Number(text) < limit;
}

function finiteFloat32(text) {
  if (!DECIMAL.test(text)) return false;
  const value = Number(text);
  return Number.isFinite(value) && Number.isFinite(Math.fround(value));
}

function header(contract) {
  return `index,${contract.column}`;
}

function valueFits(contract, text) {
  return contract.column === 'class' ? wholeBelow(text, contract.classes) : finiteFloat32(text);
}

/** The contract in one sentence, for the command line. */
function describe(contract) {
  const whole = contract.classes === 2 ? '0 or 1' : `a whole number from 0 to ${contract.classes - 1}`;
  const value = contract.column === 'class' ? `class ${whole}` : 'target a finite decimal number';
  return `header "${header(contract)}", then ${contract.rows} lines "index,${contract.column}" `
    + `with index from 0 to ${contract.rows - 1}, each once, and ${value}`;
}

function headerHint(contract, first) {
  const want = header(contract);
  const loose = first.toLowerCase().replace(/["'\s]/g, '');
  if (first === 'id,label') {
    return `This is the format of before. The header is now "${want}", and classes are written as numbers.`;
  }
  if (!first.includes(',') && first.includes(';')) {
    return 'The file uses ";" instead of ",". Excel with a German locale does this. Write the file with polars or pandas.';
  }
  if (!first.includes(',') && first.includes('\t')) return 'The file is tab-separated, not comma-separated.';
  if (loose === `,${want}` || loose === `unnamed:0,${want}`) {
    return 'The pandas index was written as a column of its own. Use df.to_csv("submission.csv", index=False).';
  }
  if (loose === want) return 'Write it exactly like that: lower case, no spaces, no quotes.';
  if (/^[0-9]/.test(first)) return 'Your file seems to have no header line at all.';
  return undefined;
}

function lineHint(line) {
  if (line === '') return 'A blank line. The file has no blank lines, also not at its end.';
  if (/^\s|\s$|\s,|,\s/.test(line)) return 'No spaces around the numbers.';
  if (line.includes('"') || line.includes("'")) return 'No quotes around the numbers.';
  if (line.includes(';')) return 'The separator is a comma.';
  const parts = line.split(',');
  if (parts.length > 2) return 'Two columns only. If the pandas index was written: df.to_csv("submission.csv", index=False).';
  if (parts.length < 2) return 'Every line needs both: the index and the prediction.';
  if (/^[0-9]+\.0*$/.test(parts[0])) return 'The index is written as a float. Write whole numbers: df["index"].astype(int).';
  if (/^0[0-9]/.test(parts[0])) return 'No leading zeros.';
  if (/^[-+]/.test(parts[0])) return 'No sign: an index is 0 or larger.';
  return undefined;
}

function classHint(contract, value) {
  const range = contract.classes === 2 ? '0 or 1' : `a whole number from 0 to ${contract.classes - 1}`;
  if (value === '' || /^(nan|null|none|na)$/i.test(value)) return 'An empty prediction. Check your predictions for NaN.';
  if (/^\s|\s$/.test(value)) return 'No spaces around the numbers.';
  if (/^[0-9]+\.[0-9]*$/.test(value)) return `Written as a float. A class is ${range}: df["class"].astype(int).`;
  if (/^(true|false)$/i.test(value)) return `Written as a truth value. A class is ${range}: df["class"].astype(int).`;
  if (/^[a-z_ -]+$/i.test(value)) return `Written as a word. A class is ${range}.`;
  return `A class is ${range}.`;
}

function targetHint(value) {
  if (value === '' || /^(nan|null|none|na)$/i.test(value)) return 'An empty prediction. Check your predictions for NaN.';
  if (/^[-+]?inf(inity)?$/i.test(value)) return 'Infinity is not a prediction.';
  if (DECIMAL.test(value)) return 'The number is too large for a float32.';
  return 'Write a decimal number such as -1.5, 3 or 2.5e-3.';
}

/**
 * Check the bytes of one file against a contract.
 *
 * bytes        Uint8Array (a Node Buffer is one)
 * contract     { rows, column, classes }
 * opts.fileName   optional, only for the ".csv" warning
 * opts.readError  the shell could not read the file: report it after the name check and stop
 *
 * Returns { errors, warnings }, fresh on every call. Each error is { key, params, msg, hint };
 * key and params are those of tools/contract.py, msg and hint are for a person.
 */
function validateBytes(bytes, contract, opts) {
  opts = opts || {};
  const errors = [];
  const warnings = [];
  const error = (key, params, msg, hint) => { errors.push({ key, params, msg, hint }); };
  const done = () => ({ errors, warnings });

  if (opts.fileName && !/\.csv$/i.test(opts.fileName)) {
    warnings.push({ msg: `File does not end in .csv: ${baseName(opts.fileName)}`, hint: 'A submission is named submission.csv.' });
  }
  if (opts.readError) {
    error('err.read', {}, opts.readError);
    return done();
  }

  if (bytes.length === 0) {
    error('err.empty', {}, 'The file is empty.');
    return done();
  }
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    error('err.bom', {}, 'The file starts with a byte order mark.',
      'Excel ("CSV UTF-8") and PowerShell write one. Write the file with polars or pandas, as UTF-8 without BOM.');
    bytes = bytes.subarray(3);
  }
  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
  } catch (e) {
    error('err.encoding', {}, 'The file is not UTF-8.',
      'Save it as UTF-8. A file redirected with ">" in PowerShell is UTF-16.');
    return done();
  }

  let lines = text.split('\n');
  if (lines[lines.length - 1] === '') lines.pop();
  lines = lines.map((line) => (line.endsWith('\r') ? line.slice(0, -1) : line));

  const want = header(contract);
  if (lines.length === 0 || lines[0] !== want) {
    const first = lines.length ? lines[0] : '';
    error('err.header', { header: want },
      `The first line must be exactly "${want}". Found: "${shown(first)}"`, headerHint(contract, first));
    return done();
  }

  const rows = lines.slice(1);
  if (rows.length !== contract.rows) {
    error('err.rows', { rows: contract.rows, found: rows.length },
      `Expected exactly ${contract.rows} lines after the header, found ${rows.length}.`,
      'One line for each test case, and no blank line at the end.');
  }

  const valueKey = `err.${contract.column}`;
  const seen = new Set();
  // For each kind of mistake: the numbers of the lines that make it.
  const found = { 'err.line': [], [valueKey]: [], 'err.index': [], 'err.duplicate': [] };
  rows.forEach((line, i) => {
    const number = i + 2;
    const parts = line.split(',');
    if (parts.length !== 2 || !WHOLE.test(parts[0])) {
      found['err.line'].push(number);
      return;
    }
    const index = wholeBelow(parts[0], contract.rows) ? Number(parts[0]) : null;
    if (!valueFits(contract, parts[1])) {
      found[valueKey].push(number);
      // The test case was named, only its prediction is wrong: it is not missing too.
      if (index !== null) seen.add(index);
    } else if (index === null) {
      found['err.index'].push(number);
    } else if (seen.has(index)) {
      found['err.duplicate'].push(number);
    } else {
      seen.add(index);
    }
  });

  const lineOf = (number) => rows[number - 2];
  const say = {
    'err.line': (n, line) => [
      `${n} line(s) are not of the form "index,${contract.column}". The first is line ${line}: "${shown(lineOf(line))}"`,
      lineHint(lineOf(line))],
    'err.class': (n, line) => [
      `${n} line(s) carry a class that is not a whole number from 0 to ${contract.classes - 1}. The first is line ${line}: "${shown(lineOf(line))}"`,
      classHint(contract, lineOf(line).split(',')[1])],
    'err.target': (n, line) => [
      `${n} line(s) carry a target that is not a finite decimal number. The first is line ${line}: "${shown(lineOf(line))}"`,
      targetHint(lineOf(line).split(',')[1])],
    'err.index': (n, line) => [
      `${n} line(s) carry an index outside 0 to ${contract.rows - 1}. The first is line ${line}: "${shown(lineOf(line))}"`,
      'The index is the row number of the test case, starting at 0.'],
    'err.duplicate': (n, line) => [
      `${n} line(s) repeat an index. The first is line ${line}: "${shown(lineOf(line))}"`,
      'Every index appears exactly once.'],
  };
  const top = { 'err.class': { max: contract.classes - 1 }, 'err.index': { max: contract.rows - 1 } };
  Object.keys(found).forEach((key) => {
    const numbers = found[key];
    if (!numbers.length) return;
    const [msg, hint] = say[key](numbers.length, numbers[0]);
    error(key, Object.assign({ n: numbers.length, line: numbers[0] }, top[key] || {}), msg, hint);
  });

  let missing = 0;
  let smallest = null;
  for (let index = 0; index < contract.rows; index++) {
    if (!seen.has(index)) {
      missing += 1;
      if (smallest === null) smallest = index;
    }
  }
  if (missing) {
    error('err.missing', { n: missing, index: smallest },
      `${missing} indices are missing. The smallest is ${smallest}.`, 'Predict every test case.');
  }
  return done();
}

const CORE = { validateBytes, describe, header, CONTRACTS };

// ============================================================ shells

const isNode = typeof process !== 'undefined' && !!(process.versions && process.versions.node);

if (typeof module !== 'undefined' && module.exports) module.exports = CORE;
if (typeof window !== 'undefined') window.CompeteValidator = CORE;

// ------------------------------------------------- command line (Node only)

function runCli(argv) {
  const fs = require('fs');

  const useColor = process.stdout.isTTY && !process.env.NO_COLOR;
  const paint = (code) => (s) => (useColor ? `\x1b[${code}m${s}\x1b[0m` : s);
  const red = paint('31;1');
  const green = paint('32;1');
  const yellow = paint('33;1');
  const dim = paint('2');
  const names = Object.keys(CONTRACTS);
  const usage = `Usage: node validate.js <submission.csv> [--competition ${names.join('|')}]\n` +
    '       node validate.js <submission.csv> --rows N (--classes K | --regression)';

  // A count as one is written: digits only, no sign, no leading zero, not too many.
  function count(text, least) {
    if (typeof text !== 'string' || !WHOLE.test(text) || text.length > DIGITS_MAX) return null;
    const n = Number(text);
    return n >= least ? n : null;
  }

  function parseArgs(args) {
    const opts = { file: null, competition: null, rows: null, classes: null, regression: false };
    for (let i = 0; i < args.length; i++) {
      const a = args[i];
      if (a === '--competition') opts.competition = args[++i];
      else if (a === '--rows') opts.rows = args[++i] === undefined ? '' : args[i];
      else if (a === '--classes') opts.classes = args[++i] === undefined ? '' : args[i];
      else if (a === '--regression') opts.regression = true;
      else if (a === '-h' || a === '--help') opts.help = true;
      else if (!opts.file && !a.startsWith('--')) opts.file = a;
      else { console.error(`${red('[ERROR]')} unexpected argument: ${a}\n${usage}`); process.exit(2); }
    }
    return opts;
  }

  const opts = parseArgs(argv);
  if (opts.help || !opts.file) {
    console.log(usage);
    process.exit(opts.help ? 0 : 2);
  }
  let contract;
  let against;
  const named = opts.rows !== null || opts.classes !== null || opts.regression;
  if (named) {
    const rows = count(opts.rows, 1);
    const classes = opts.classes === null ? null : count(opts.classes, 2);
    if (opts.competition !== null || rows === null || opts.regression === (opts.classes !== null) ||
        (opts.classes !== null && classes === null)) {
      console.error(`${red('[ERROR]')} a contract is --rows N with --classes K (K >= 2) or --regression, and no --competition\n${usage}`);
      process.exit(2);
    }
    contract = opts.regression ? { rows, column: 'target', classes: 0 } : { rows, column: 'class', classes };
    against = 'this contract';
  } else {
    const name = opts.competition === null ? names[0] : opts.competition;
    // Own keys only: `name in CONTRACTS` is also true for "constructor" and "__proto__".
    if (!Object.prototype.hasOwnProperty.call(CONTRACTS, name)) {
      console.error(`${red('[ERROR]')} no such competition: ${name}\n${usage}`);
      process.exit(2);
    }
    contract = CONTRACTS[name];
    against = name;
  }

  const file = opts.file;
  let result = null;

  // The two checks that happen before anything is read, and report nothing else.
  if (!fs.existsSync(file)) {
    result = { errors: [{ msg: `File not found: ${file}`, hint: 'Check the path and file name.' }], warnings: [] };
  } else if (!fs.statSync(file).isFile()) {
    result = { errors: [{ msg: `Not a regular file: ${file}` }], warnings: [] };
  } else {
    let bytes = new Uint8Array(0);
    let readError = null;
    try { bytes = fs.readFileSync(file); }
    catch (e) { readError = `Cannot read file: ${e.message}`; }
    result = validateBytes(bytes, contract, { fileName: file, readError });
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
    console.log(red(`\n✗ ${baseName(file)} is NOT a valid submission for ${against} (${result.errors.length} error(s)).`));
    console.log(dim(`  The contract: ${describe(contract)}.`));
    process.exit(1);
  }
  console.log(`${green('[SUCCESS]')} ${baseName(file)} is a valid submission for ${against}.`);
  process.exit(0);
}

// Only when this file was started as a program, never on import and never in a browser.
if (isNode && typeof require !== 'undefined' && typeof module !== 'undefined' && require.main === module) {
  runCli(process.argv.slice(2));
}
