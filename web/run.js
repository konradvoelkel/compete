/*
 * run.js - the submit page's button "make the predictions here, from the code"
 * (DEVELOPMENT_PLAN.md §26, variant B of submitting).
 *
 * Takes the code files chosen in the form, lets web/runner.js run them in Pyodide in a Web
 * Worker, and puts what the program wrote into the form's own file fields: submission.csv
 * where the predictions go (web/check.js then checks it like a file picked by hand, with the
 * one core, tools/validate.js), margins.csv if there is one, and a short UMGEBUNG.md that says
 * where the file was made and with which versions. Nothing is uploaded here; the form is sent
 * by its own button, as before.
 *
 * A worker and not this page: a program that never ends would freeze the tab, and a worker
 * can be ended from outside. It gets one job and is thrown away after it.
 *
 * No text of its own: every word comes from data-* attributes that tools/sitelib.py fills
 * from STRINGS (CLAUDE.md, "Was beisst" 7). Never innerHTML: what a program prints and what
 * its traceback says is untrusted input, even though it is the visitor's own.
 */
'use strict';

(function () {
  var box = document.getElementById('run');
  var go = document.getElementById('run-go');
  var state = document.getElementById('run-state');
  var log = document.getElementById('run-log');
  var code = document.getElementById('code');
  var csv = document.getElementById('csv');
  if (!box || !go || !state || !log || !code || !csv) return;
  // Without these three there is no way to run anything or to hand the result to the form.
  if (!window.Worker || !window.DataTransfer || !window.File) return;
  box.hidden = false;

  var text = function (key) { return box.getAttribute('data-' + key) || ''; };
  var number = function (key) { return parseInt(text(key), 10) || 0; };
  var PREDICTIONS = 'submission.csv';
  var MARGINS = 'margins.csv';
  var ENVIRONMENT = 'UMGEBUNG.md';

  function say(key, params) {
    var sentence = text(key);
    Object.keys(params || {}).forEach(function (name) {
      sentence = sentence.replace('{' + name + '}', String(params[name]));
    });
    state.textContent = sentence;
  }

  function print(line) {
    log.hidden = false;
    log.appendChild(document.createTextNode(line + '\n'));
  }

  // Which file is the program: main.py, or the only Python file there is.
  function entryOf(files) {
    var python = files.filter(function (file) { return /\.py$/.test(file.name); });
    var named = python.filter(function (file) { return file.name === text('entry'); });
    if (named.length) return named[0].name;
    return python.length === 1 ? python[0].name : '';
  }

  // Into a file field, as if it had been picked: the form sends it like any other file.
  function place(input, name, bytes, type) {
    if (!input) return;
    var files = new DataTransfer();
    files.items.add(new File([bytes], name, { type: type }));
    input.files = files.files;
    input.setAttribute('data-written', 'yes');
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  // Take back what an earlier run put into a field. A file somebody picked themselves stays.
  // Without this, a run that fails would leave the predictions of the code before it in the
  // form, next to code that never made them.
  function takeBack(input) {
    if (!input || input.getAttribute('data-written') !== 'yes') return;
    input.value = '';
    input.removeAttribute('data-written');
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  // A file picked by hand is nobody's but the visitor's, whatever was in the field before.
  [csv, document.getElementById('margins'), document.getElementById('environment')].forEach(function (input) {
    if (!input) return;
    input.addEventListener('change', function (event) {
      if (event.isTrusted) input.removeAttribute('data-written');
    });
  });

  // A number with one decimal, written as the page's language writes it.
  function decimal(value) {
    var places = { minimumFractionDigits: 1, maximumFractionDigits: 1 };
    return value.toLocaleString(document.documentElement.lang || undefined, places);
  }

  function hex(buffer) {
    return Array.prototype.map.call(new Uint8Array(buffer), function (byte) {
      return ('0' + byte.toString(16)).slice(-2);
    }).join('');
  }

  // Where the predictions were made and with what. Key and value, no sentence but the first.
  function environment(entry, result, digest) {
    var lines = ['# ' + ENVIRONMENT, '', text('env'), ''];
    lines.push('- pyodide: ' + result.versions.pyodide);
    Object.keys(result.versions).sort().forEach(function (name) {
      if (name !== 'pyodide') lines.push('- ' + name + ': ' + result.versions[name]);
    });
    lines.push('- entry: ' + entry);
    if (digest) lines.push('- sha256 ' + PREDICTIONS + ': ' + digest);
    return lines.join('\n') + '\n';
  }

  function finish(entry, result) {
    if (!result.ok) {
      if (result.kind === 'error') print(result.detail);
      say(result.kind === 'exit' ? 'exit' : 'failed', { status: result.detail });
      return;
    }
    if (result.tooLarge.indexOf(PREDICTIONS) !== -1) return say('toolarge', { name: PREDICTIONS });
    var predictions = result.files[PREDICTIONS];
    if (!predictions) return say('nocsv', { name: PREDICTIONS });

    place(csv, PREDICTIONS, predictions, 'text/csv');
    if (result.files[MARGINS]) place(document.getElementById('margins'), MARGINS, result.files[MARGINS], 'text/csv');
    var note = document.getElementById('environment');
    var written = function (digest) {
      // A file somebody chose themselves stays; the one of an earlier run was taken back.
      if (note && !note.files.length) place(note, ENVIRONMENT, environment(entry, result, digest), 'text/markdown');
      say('done', { name: PREDICTIONS, seconds: decimal(result.seconds) });
    };
    if (window.crypto && window.crypto.subtle) {
      window.crypto.subtle.digest('SHA-256', predictions).then(hex).then(written, function () { written(''); });
    } else {
      written('');
    }
  }

  function start(files, entry) {
    var worker = new Worker(text('worker'));
    var over = false;
    var clock = 0;
    function end() {
      over = true;
      window.clearTimeout(clock);
      worker.terminate();
      go.disabled = false;
    }
    // The limit is for the program. How long Pyodide takes to arrive depends on the line.
    function limit() {
      clock = window.setTimeout(function () {
        if (over) return;
        end();
        say('timeout', { seconds: number('seconds') });
      }, number('seconds') * 1000);
    }

    worker.onmessage = function (event) {
      if (over) return;
      var message = event.data;
      if (message.kind === 'out' || message.kind === 'err') print(message.value);
      else if (message.kind === 'state') { limit(); say('running', { entry: entry }); }
      else if (message.kind === 'failed') { end(); print(message.value); say('broken'); }
      else if (message.kind === 'done') { end(); finish(entry, message.value); }
    };
    worker.onerror = function () {
      if (over) return;
      end();
      say('broken');
    };
    worker.postMessage({
      pyodide: text('pyodide'),
      entry: entry,
      files: files,
      data: [{ name: text('data-name'), url: text('data-url') }],
      packages: text('packages').split(' ').filter(Boolean),
      outputs: [
        { name: PREDICTIONS, max: number('csv-max') },
        { name: MARGINS, max: number('margins-max') },
      ],
    });
  }

  go.addEventListener('click', function () {
    var chosen = Array.prototype.slice.call(code.files || []);
    var entry = entryOf(chosen);
    while (log.firstChild) log.removeChild(log.firstChild);
    log.hidden = true;
    if (!chosen.length || !entry) {
      // The code field sits among the optional ones: open them, so the next step is in sight.
      var fold = code.closest('details');
      if (fold) fold.open = true;
      code.focus();
      return say(chosen.length ? 'noentry' : 'nocode', { entry: text('entry') });
    }
    go.disabled = true;
    [csv, document.getElementById('margins'), document.getElementById('environment')].forEach(takeBack);
    say('loading', { mb: text('mb') });
    Promise.all(chosen.map(function (file) {
      return file.arrayBuffer().then(function (buffer) { return { name: file.name, bytes: new Uint8Array(buffer) }; });
    })).then(
      function (files) { start(files, entry); },
      function () { go.disabled = false; say('unreadable'); }
    );
  });
})();
