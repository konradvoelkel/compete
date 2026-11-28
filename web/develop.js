/*
 * develop.js - the page "Develop": an editor for one Python file, and the button that trains
 * and predicts with it in the browser (DEVELOPMENT_PLAN.md §27).
 *
 * The file in the editor has to provide train(x, y) and predict(x). web/runner.js runs it in
 * Pyodide in a module worker, through web/harness.py, which says what the two get and return.
 * The predictions come back as submission.csv and are put into the page's own check box,
 * where web/check.js checks them with the one core, tools/validate.js. Nothing is uploaded
 * here. Who goes on to submit takes the code, the file and a note on the environment along in
 * the browser's session storage; web/handover.js puts them into the form there.
 *
 * A worker and not this page: code that never ends would freeze the tab, and a worker can be
 * ended from outside. It gets one job and is thrown away after it. A run has no limit of time
 * (the owner, 2026-11-23: it is the visitor's own machine); it ends when the model is done or
 * when the visitor stops it, and while it goes the page asks before it is left (§46).
 *
 * No text of its own: every word comes from data-* attributes that tools/sitelib.py fills
 * from STRINGS (CLAUDE.md, "Was beisst" 7). Never innerHTML: what a model prints and what its
 * traceback says is untrusted input, even though it is the visitor's own.
 */
'use strict';

(function () {
  var box = document.getElementById('develop');
  var editor = document.getElementById('editor');
  var go = document.getElementById('run-go');
  var state = document.getElementById('run-state');
  var log = document.getElementById('run-log');
  // What the model prints, inside the box that scrolls: a program's output (<samp>).
  var out = document.getElementById('run-out') || log;
  var note = document.getElementById('editor-state');
  var csv = document.getElementById('csv');
  // The example's block is not called #example: that is the address of the way in "start with
  // the example", and a block of that name, reachable by the keyboard, would take the focus
  // the address is meant to give the editor (§42.3 Nr. 20).
  var example = document.getElementById('example-code');
  if (!box || !editor || !go || !state || !log || !note || !csv || !example) return;
  // Above the editor while it is empty: the way to start with the example (§51). Pages made
  // before it have none.
  var offer = document.getElementById('example-start');
  var take = document.getElementById('example-take');
  // Without these there is no way to run anything or to hand the result to the check.
  if (!window.Worker || !window.DataTransfer || !window.File || !window.CompeteValidator) return;
  box.hidden = false;

  var text = function (key) { return box.getAttribute('data-' + key) || ''; };
  var number = function (key) { return parseInt(text(key), 10) || 0; };
  var next = document.getElementById('next');
  // While a run goes: the button that ends it, and how long the model has been at it. Pages
  // made before §46 have neither, and a run there goes until it is done.
  var stop = document.getElementById('run-stop');
  var clock = document.getElementById('run-clock');
  var ENVIRONMENT = 'UMGEBUNG.md';
  var INDENT = '    ';

  // The browser's own storage, for this tab only. Where it is refused (private windows of
  // some browsers), the page works without it: nothing is remembered and nothing handed over.
  var store = (function () {
    try {
      var probe = 'compete.probe';
      window.sessionStorage.setItem(probe, '1');
      window.sessionStorage.removeItem(probe);
      return window.sessionStorage;
    } catch (refused) {
      return null;
    }
  })();
  var KEPT = 'compete.' + text('slug') + '.code';
  var HANDOVER = 'compete.' + text('slug') + '.handover';
  function keep(key, value) {
    if (!store) return;
    try { store.setItem(key, value); } catch (full) { /* then it is not kept */ }
  }
  // The editor is kept a moment after the last key, not with every key: it may hold a file of
  // a quarter of a megabyte, and writing it each time slows the typing (§42.3 Nr. 26). Leaving
  // the page writes at once.
  var later = 0;
  function keepSoon() {
    window.clearTimeout(later);
    later = window.setTimeout(function () { later = 0; keep(KEPT, editor.value); }, 300);
  }
  window.addEventListener('pagehide', function () {
    if (!later) return;
    window.clearTimeout(later);
    later = 0;
    keep(KEPT, editor.value);
  });

  function fill(sentence, params) {
    Object.keys(params || {}).forEach(function (name) {
      sentence = sentence.replace('{' + name + '}', String(params[name]));
    });
    return sentence;
  }
  function say(key, params) { state.textContent = fill(text(key), params); }
  function remark(key) { note.textContent = key ? text('editor-' + key) : ''; }

  function print(line) {
    log.hidden = false;
    out.appendChild(document.createTextNode(line + '\n'));
  }

  // Leaving the page ends the run, and a long one is lost with it: while one goes, the browser
  // asks first. The guard is there only then, so that it costs nothing otherwise.
  function guard(event) {
    event.preventDefault();
    event.returnValue = '';
  }

  // While a run goes, the button stays where it is and does nothing: one that is disabled
  // while it has the focus drops it (DEVELOPMENT_PLAN.md §42.3 Nr. 5).
  function busy(on) {
    go.setAttribute('aria-disabled', String(on));
    if (stop) stop.hidden = !on;
    if (clock && !on) clock.hidden = true;
    if (on) window.addEventListener('beforeunload', guard);
    else window.removeEventListener('beforeunload', guard);
  }
  function idle() { return go.getAttribute('aria-disabled') !== 'true'; }

  // A duration as a clock shows it: m:ss, and h:mm:ss from the first hour on.
  function duration(milliseconds) {
    var whole = Math.floor(milliseconds / 1000);
    var two = function (n) { return (n < 10 ? '0' : '') + n; };
    var hours = Math.floor(whole / 3600);
    var minutes = Math.floor(whole / 60) % 60;
    var seconds = whole % 60;
    return hours ? hours + ':' + two(minutes) + ':' + two(seconds) : minutes + ':' + two(seconds);
  }

  // ---- the editor ----

  // What was last put into the editor from outside. Code that differs from it is the
  // visitor's work, and neither the example nor a file replaces it unasked.
  var given = '';
  function unsaved() { return editor.value.trim() !== '' && editor.value !== given; }
  function put(source) {
    editor.value = source;
    given = source;
    keep(KEPT, source);
    stale();
    starting();
  }
  function starting() { if (offer && take) offer.hidden = editor.value.trim() !== ''; }

  editor.addEventListener('input', function () { keepSoon(); remark(''); stale(); starting(); });
  if (offer && take) {
    take.addEventListener('click', function () {
      // Only into an empty editor, like the button in the example: code somebody wrote stays.
      if (!editor.value.trim()) put(example.textContent);
      editor.focus();
    });
  }

  // Tab indents. Escape lets the next Tab through, so the keyboard gets out of the editor.
  var released = false;
  editor.addEventListener('keydown', function (event) {
    // Ctrl+Enter (Cmd+Enter on a Mac) runs what is in the editor, as the button below it does.
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      if (idle()) go.click();
      return;
    }
    if (event.key === 'Escape') { released = true; return; }
    if (event.key !== 'Tab' || event.ctrlKey || event.altKey || event.metaKey) { released = false; return; }
    if (released || event.shiftKey) { released = false; return; }
    event.preventDefault();
    editor.setRangeText(INDENT, editor.selectionStart, editor.selectionEnd, 'end');
    keepSoon();
    stale();
  });
  editor.addEventListener('blur', function () { released = false; });

  // The button in the example: into the editor while that is empty, else onto the clipboard,
  // so that code somebody wrote is never replaced by it.
  var copy = document.getElementById('example-copy');
  var copyState = document.getElementById('example-state');
  if (copy && copyState) {
    copy.hidden = false;
    copy.addEventListener('click', function () {
      var told = function (key) { copyState.textContent = text('editor-' + key); };
      if (!editor.value.trim()) {
        put(example.textContent);
        editor.focus();
        return told('taken');
      }
      if (!navigator.clipboard || !navigator.clipboard.writeText) return told('nocopy');
      navigator.clipboard.writeText(example.textContent).then(
        function () { told('copied'); },
        function () { told('nocopy'); }
      );
    });
  }

  var load = document.getElementById('load');
  if (load) {
    load.addEventListener('change', function () {
      var file = load.files && load.files[0];
      if (!file) return;
      load.value = '';
      if (unsaved()) return remark('dirty');
      if (file.size > number('code-max')) return remark('toolarge');
      file.text().then(function (source) { remark(''); put(source); }, function () { remark('unreadable'); });
    });
  }

  var save = document.getElementById('save');
  if (save) {
    save.addEventListener('click', function () {
      var link = document.createElement('a');
      var address = URL.createObjectURL(new Blob([editor.value], { type: 'text/x-python' }));
      link.href = address;
      link.download = text('model');
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.setTimeout(function () { URL.revokeObjectURL(address); }, 1000);
    });
  }

  // ---- the result ----

  // The predictions of the last run, and the code that made them. Any change to the code
  // makes them stale: the file below would no longer be the output of the code above.
  var made = null;
  function show(name, bytes) {
    var files = new DataTransfer();
    if (bytes) files.items.add(new File([bytes], name, { type: 'text/csv' }));
    csv.files = files.files;
    csv.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function stale() {
    // What waits for the submit page is the output of code that is no longer in the editor.
    if (store) store.removeItem(HANDOVER);
    if (next) next.hidden = true;
    if (!made) return;
    made = null;
    show('', null);
    state.textContent = '';
  }

  function hex(buffer) {
    return Array.prototype.map.call(new Uint8Array(buffer), function (byte) {
      return ('0' + byte.toString(16)).slice(-2);
    }).join('');
  }

  // Where the predictions were made and with what. Key and value, no sentence but the first.
  function environment(result, digest) {
    var lines = ['# ' + ENVIRONMENT, '', text('env'), ''];
    lines.push('- pyodide: ' + result.versions.pyodide);
    Object.keys(result.versions).sort().forEach(function (name) {
      if (name !== 'pyodide') lines.push('- ' + name + ': ' + result.versions[name]);
    });
    lines.push('- model: ' + text('model'));
    if (digest) lines.push('- sha256 ' + text('csv') + ': ' + digest);
    return lines.join('\n') + '\n';
  }

  function decimal(value) {
    var places = { minimumFractionDigits: 1, maximumFractionDigits: 1 };
    return value.toLocaleString(document.documentElement.lang || undefined, places);
  }

  function finish(source, result) {
    if (!result.ok) {
      if (result.kind === 'error') print(result.detail);
      var known = ['exit', 'missing', 'type', 'shape', 'dtype'].indexOf(result.kind) !== -1;
      return say(known ? result.kind : 'failed', {
        status: result.detail, name: result.name, got: result.got, want: result.want,
      });
    }
    var name = text('csv');
    var predictions = result.files[name];
    made = { code: source };
    show(name, predictions);
    say('done', { name: name, seconds: decimal(result.seconds) });

    // Going on is offered for a file the check accepts; the check itself is web/check.js.
    var checkBox = document.getElementById('check');
    var contract = window.CompeteValidator.contractFrom(function (key) {
      return checkBox.getAttribute('data-' + key) || '';
    });
    var verdict = window.CompeteValidator.validateBytes(predictions, contract, { fileName: name });
    if (verdict.errors.length || !next || !store) return;
    var handOver = function (digest) {
      if (!made || made.code !== source) return;
      keep(HANDOVER, JSON.stringify({
        code: source,
        csv: new TextDecoder('utf-8').decode(predictions),
        environment: environment(result, digest),
      }));
      next.hidden = false;
    };
    if (window.crypto && window.crypto.subtle) {
      window.crypto.subtle.digest('SHA-256', predictions).then(hex).then(handOver, function () { handOver(''); });
    } else {
      handOver('');
    }
  }

  // ---- the run ----

  // Where the page may start a worker from, said once: the runner on this origin, under
  // /assets/, and nothing else. Under Trusted Types (require-trusted-types-for 'script' and
  // trusted-types compete-worker in the CSP) a worker starts only from what this policy let
  // through; without them it changes nothing (DEVELOPMENT_PLAN.md §42.3 Nr. 32).
  var policy = null;
  try {
    policy = window.trustedTypes ? window.trustedTypes.createPolicy('compete-worker', {
      createScriptURL: function (address) {
        var url = new URL(address, window.location.href);
        if (url.origin !== window.location.origin || url.pathname.indexOf('/assets/') !== 0) {
          throw new TypeError('no worker from there');
        }
        return url.href;
      },
    }) : null;
  } catch (refused) {
    // A CSP that names other policies: the run will say that it could not start.
    policy = null;
  }

  // Ends the run that goes, as its button does; null while none goes.
  var current = null;

  function start(source) {
    // A module worker: Pyodide's loader is a module and runs in no classic worker.
    var from = policy ? policy.createScriptURL(text('worker')) : text('worker');
    var worker = new Worker(from, { type: 'module' });
    var over = false;
    // When train() began, 0 while Pyodide and torch are still arriving: the clock is for the
    // model, and how long the loading takes depends on the line (§53). A timer in a tab in the background fires
    // seldom; the clock reads the time anew each time, so it is never behind for long.
    var began = 0;
    var ticking = 0;
    function end() {
      over = true;
      current = null;
      window.clearInterval(ticking);
      worker.terminate();
      busy(false);
    }
    function tick() {
      clock.textContent = fill(text('clock'), { time: duration(Date.now() - began) });
    }
    function timing() {
      began = Date.now();
      if (!clock) return;
      tick();
      clock.hidden = false;
      ticking = window.setInterval(tick, 1000);
    }
    current = function () {
      if (over) return;
      var lasted = Date.now() - began;
      end();
      if (began) say('stopped', { time: duration(lasted) });
      else say('cancelled');
    };

    worker.onmessage = function (event) {
      if (over) return;
      var message = event.data;
      if (message.kind === 'out' || message.kind === 'err') print(message.value);
      // Until train() begins, the page goes on saying that Pyodide and torch load: the runner's
      // 'state' comes before torch and before the model is imported. Then train alone, with the
      // clock, and from predict() on the whole sentence (§53).
      else if (message.kind === 'phase' && message.value === 'train') { if (!began) timing(); say('training'); }
      else if (message.kind === 'phase' && message.value === 'predict') say('running');
      else if (message.kind === 'failed') { end(); print(message.value); say('broken'); }
      else if (message.kind === 'done') { end(); finish(source, message.value); }
    };
    worker.onerror = function () {
      if (over) return;
      end();
      say('broken');
    };
    worker.postMessage({
      pyodide: text('pyodide'),
      harness: text('harness'),
      torch: text('torch'),
      model: { name: text('model'), bytes: new TextEncoder().encode(source) },
      data: { name: text('data-name'), url: text('data-url') },
      packages: text('packages').split(' ').filter(Boolean),
      header: text('header'),
      output: { name: text('csv'), max: number('csv-max') },
    });
  }

  // The focus goes back to the button that starts a run: the one that was pressed is gone.
  if (stop) {
    stop.addEventListener('click', function () {
      if (!current) return;
      current();
      go.focus();
    });
  }

  go.addEventListener('click', function () {
    if (!idle()) return;
    var source = editor.value;
    out.replaceChildren();
    log.hidden = true;
    stale();
    if (!source.trim()) {
      editor.focus();
      return say('empty');
    }
    busy(true);
    say('loading', { mb: text('mb') });
    try {
      start(source);
    } catch (refused) {
      // No worker at all (a policy refused it): say so, and the button is free again.
      busy(false);
      say('broken');
    }
  });

  // ---- arriving ----

  var kept = store ? store.getItem(KEPT) : null;
  if (kept) {
    editor.value = kept;
    // Back from the submit page, or the page was loaded again: what a run of this very code
    // left for the form is still good, and the way on is still there.
    try {
      var waiting = JSON.parse((store && store.getItem(HANDOVER)) || 'null');
      if (next && waiting && waiting.code === kept) next.hidden = false;
    } catch (unreadable) { /* then there is nothing to go on with */ }
    // Asked for the example, but there is work in the editor: it stays, and the page says why.
    if (window.location.hash === '#example' && unsaved()) remark('dirty');
  } else if (window.location.hash === '#example') {
    put(example.textContent);
  }
  starting();
  // Asked for the example: the editor it went into (or the work that stays) is where one lands
  // (§42.3 Nr. 20).
  if (window.location.hash === '#example') editor.focus();
  if (window.location.hash === '#file' && load) {
    load.focus();
    load.scrollIntoView();
  }
})();
