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
 *   - class is a whole number from 0 to k - 1 (binary: 0 or 1). Where each of k classes is
 *     there or not (inclusive), the columns are class_0 to class_{k-1}, each 0 or 1. In a
 *     regression the column is called target (target_0 to target_{d-1} for d values) and holds
 *     a decimal number that is finite in the labels' type (float16, float32 or float64);
 *   - a whole number is digits only: no sign, no leading zero, no decimal point.
 *
 * Nothing is corrected silently: a file that deviates is not valid.
 *
 * Two shells, one core (DEVELOPMENT_PLAN.md §18.1):
 *
 *   Command line (Node.js >= 16, no dependencies):
 *     node validate.js <submission.csv> [--competition NAME]
 *     node validate.js <submission.csv> --rows N (--classes K [--inclusive] |
 *                      --regression [--targets D] [--dtype float16|float32|float64])
 *   The second form names the contract itself: what the check page of every competition
 *   prints, also of one that is not in CONTRACTS (made on the moderation page, §43.7).
 *   Browser (the check page loads this file and calls the core):
 *     CompeteValidator.validateBytes(bytes, contract, { fileName })
 *   where the contract comes from the page: CompeteValidator.contractFrom(read), read(key)
 *   giving each data-* attribute.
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

// The contract of each competition, as tools/contract.py writes it (Contract.as_json()): how
// many test cases, what is predicted (class or target), the number of classes (0 for a
// regression), and where it is not the plain case, kind "inclusive", targets d and dtype. The
// check page passes its own from the build; the command line reads this table, and a test holds
// it against the competitions' own.
const CONTRACTS = {
  geomforms1: { rows: 4000, column: 'class', classes: 2 },
};

const WHOLE = /^(0|[1-9][0-9]*)$/;
const DECIMAL = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?$/;
// A whole number with more digits is not read as a number at all (as in tools/contract.py).
const DIGITS_MAX = 9;
const MAX_SHOWN = 40;
// The types a regression's labels may have. A float16 is finite below 65520: from there on a
// value rounds to infinity (as Python's struct does it).
const FLOATS = ['float16', 'float32', 'float64'];
const FLOAT16_LIMIT = 65520;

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

function finiteAs(text, dtype) {
  if (!DECIMAL.test(text)) return false;
  const value = Number(text);
  if (!Number.isFinite(value)) return false;
  if (dtype === 'float16') return Math.abs(value) < FLOAT16_LIMIT;
  if (dtype === 'float32') return Number.isFinite(Math.fround(value));
  return true;
}

/**
 * The contract as the checks use it, from what tools/contract.py writes: its kind
 * ("classification", "inclusive" or "regression"), its columns, and the key of a prediction
 * that does not fit.
 */
function shape(contract) {
  const regression = contract.column === 'target';
  const kind = regression ? 'regression' : (contract.kind === 'inclusive' ? 'inclusive' : 'classification');
  const width = kind === 'inclusive' ? contract.classes : (regression ? (contract.targets || 1) : 1);
  const stem = regression ? 'target' : 'class';
  const columns = [];
  if (width === 1) columns.push(stem);
  else for (let at = 0; at < width; at++) columns.push(`${stem}_${at}`);
  return {
    rows: contract.rows,
    classes: contract.classes,
    kind,
    width,
    columns,
    dtype: regression ? (contract.dtype || 'float32') : '',
    valueKey: { classification: 'class', inclusive: 'label', regression: 'target' }[kind],
  };
}

function header(contract) {
  return ['index', ...shape(contract).columns].join(',');
}

function valueFits(form, text) {
  if (form.kind === 'classification') return wholeBelow(text, form.classes);
  if (form.kind === 'inclusive') return text === '0' || text === '1';
  return finiteAs(text, form.dtype);
}

/** The contract in one sentence, for the command line. */
function describe(contract) {
  const form = shape(contract);
  let value;
  if (form.kind === 'classification') {
    const whole = form.classes === 2 ? '0 or 1' : `a whole number from 0 to ${form.classes - 1}`;
    value = `class ${whole}`;
  } else if (form.kind === 'inclusive') {
    value = `each of ${form.columns.join(', ')} 0 or 1`;
  } else {
    value = `${form.columns.join(', ')} each a decimal number that is finite as a ${form.dtype}`;
  }
  return `header "${header(contract)}", then ${form.rows} lines "${header(contract)}" `
    + `with index from 0 to ${form.rows - 1}, each once, and ${value}`;
}

/**
 * The contract a page names in its data-* attributes, the way tools/sitelib.py writes them
 * (check_attributes()): read(key) gives the attribute data-<key>, '' where there is none.
 */
function contractFrom(read) {
  const contract = {
    rows: parseInt(read('rows'), 10) || 0,
    column: read('column'),
    classes: parseInt(read('classes'), 10) || 0,
  };
  if (read('kind')) contract.kind = read('kind');
  if (read('targets')) contract.targets = parseInt(read('targets'), 10) || 0;
  if (read('dtype')) contract.dtype = read('dtype');
  return contract;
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

function lineHint(form, line) {
  if (line === '') return 'A blank line. The file has no blank lines, also not at its end.';
  if (/^\s|\s$|\s,|,\s/.test(line)) return 'No spaces around the numbers.';
  if (line.includes('"') || line.includes("'")) return 'No quotes around the numbers.';
  if (line.includes(';')) return 'The separator is a comma.';
  const parts = line.split(',');
  const fields = form.width + 1;
  if (parts.length > fields) {
    return `${fields} columns only. If the pandas index was written: df.to_csv("submission.csv", index=False).`;
  }
  if (parts.length < fields) {
    return fields === 2 ? 'Every line needs both: the index and the prediction.'
      : `Every line needs the index and ${form.width} predictions.`;
  }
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

function labelHint(value) {
  if (value === '' || /^(nan|null|none|na)$/i.test(value)) return 'An empty prediction. Check your predictions for NaN.';
  if (/^[0-9]+\.[0-9]*$/.test(value)) return 'Written as a float. Each class column is 0 or 1: df.astype(int).';
  if (/^(true|false)$/i.test(value)) return 'Written as a truth value. Each class column is 0 or 1: df.astype(int).';
  return 'Each class column is 0 or 1.';
}

function targetHint(form, value) {
  if (value === '' || /^(nan|null|none|na)$/i.test(value)) return 'An empty prediction. Check your predictions for NaN.';
  if (/^[-+]?inf(inity)?$/i.test(value)) return 'Infinity is not a prediction.';
  if (DECIMAL.test(value)) return `The number is too large for a ${form.dtype}.`;
  return 'Write a decimal number such as -1.5, 3 or 2.5e-3.';
}

/** The first prediction of a line that does not fit: what the hints talk about. */
function firstUnfit(form, line) {
  return line.split(',').slice(1).find((part) => !valueFits(form, part)) || '';
}

/**
 * Check the bytes of one file against a contract.
 *
 * bytes        Uint8Array (a Node Buffer is one)
 * contract     { rows, column, classes } and, where not the plain case, kind, targets, dtype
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

  const form = shape(contract);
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

  const valueKey = `err.${form.valueKey}`;
  const seen = new Set();
  // For each kind of mistake: the numbers of the lines that make it.
  const found = { 'err.line': [], [valueKey]: [], 'err.index': [], 'err.duplicate': [] };
  rows.forEach((line, i) => {
    const number = i + 2;
    const parts = line.split(',');
    if (parts.length !== form.width + 1 || !WHOLE.test(parts[0])) {
      found['err.line'].push(number);
      return;
    }
    const index = wholeBelow(parts[0], contract.rows) ? Number(parts[0]) : null;
    if (!parts.slice(1).every((part) => valueFits(form, part))) {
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
      `${n} line(s) are not of the form "${want}". The first is line ${line}: "${shown(lineOf(line))}"`,
      lineHint(form, lineOf(line))],
    'err.class': (n, line) => [
      `${n} line(s) carry a class that is not a whole number from 0 to ${contract.classes - 1}. The first is line ${line}: "${shown(lineOf(line))}"`,
      classHint(contract, lineOf(line).split(',')[1])],
    'err.label': (n, line) => [
      `${n} line(s) carry a class column that is not 0 or 1. The first is line ${line}: "${shown(lineOf(line))}"`,
      labelHint(firstUnfit(form, lineOf(line)))],
    'err.target': (n, line) => [
      `${n} line(s) carry a target that is not a decimal number finite as a ${form.dtype}. The first is line ${line}: "${shown(lineOf(line))}"`,
      targetHint(form, firstUnfit(form, lineOf(line)))],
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

const CORE = { validateBytes, describe, header, contractFrom, CONTRACTS };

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
    '       node validate.js <submission.csv> --rows N (--classes K [--inclusive] |\n' +
    '                        --regression [--targets D] [--dtype float16|float32|float64])';

  // A count as one is written: digits only, no sign, no leading zero, not too many.
  function count(text, least) {
    if (typeof text !== 'string' || !WHOLE.test(text) || text.length > DIGITS_MAX) return null;
    const n = Number(text);
    return n >= least ? n : null;
  }

  function parseArgs(args) {
    const opts = {
      file: null, competition: null, rows: null, classes: null, regression: false,
      inclusive: false, targets: null, dtype: null,
    };
    for (let i = 0; i < args.length; i++) {
      const a = args[i];
      if (a === '--competition') opts.competition = args[++i];
      else if (a === '--rows') opts.rows = args[++i] === undefined ? '' : args[i];
      else if (a === '--classes') opts.classes = args[++i] === undefined ? '' : args[i];
      else if (a === '--regression') opts.regression = true;
      else if (a === '--inclusive') opts.inclusive = true;
      else if (a === '--targets') opts.targets = args[++i] === undefined ? '' : args[i];
      else if (a === '--dtype') opts.dtype = args[++i] === undefined ? '' : args[i];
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
  const named = opts.rows !== null || opts.classes !== null || opts.regression || opts.inclusive
    || opts.targets !== null || opts.dtype !== null;
  if (named) {
    const rows = count(opts.rows, 1);
    const classes = opts.classes === null ? null : count(opts.classes, 2);
    const targets = opts.targets === null ? 1 : count(opts.targets, 1);
    const dtype = opts.dtype === null ? 'float32' : opts.dtype;
    const wrong = opts.competition !== null || rows === null || opts.regression === (opts.classes !== null)
      || (opts.classes !== null && classes === null)
      || (opts.regression && (opts.inclusive || targets === null || targets > 1000 || !FLOATS.includes(dtype)))
      || (!opts.regression && (opts.targets !== null || opts.dtype !== null))
      || (opts.inclusive && classes !== null && classes > 1000);
    if (wrong) {
      console.error(`${red('[ERROR]')} a contract is --rows N with --classes K (K >= 2, --inclusive for columns of 0 or 1) `
        + `or --regression (--targets D, --dtype float16|float32|float64), and no --competition\n${usage}`);
      process.exit(2);
    }
    if (opts.regression) {
      contract = { rows, column: 'target', classes: 0 };
      if (targets !== 1) contract.targets = targets;
      if (dtype !== 'float32') contract.dtype = dtype;
    } else {
      contract = { rows, column: 'class', classes };
      if (opts.inclusive) contract.kind = 'inclusive';
    }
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
