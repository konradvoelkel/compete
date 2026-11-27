/*
 * runner.js - trains a participant's model in Pyodide and hands back the predictions it made
 * (DEVELOPMENT_PLAN.md §26 and §27: the predictions are made in the browser, from the code
 * that is handed in).
 *
 * One core with two shells, like tools/validate.js. In the browser this file is a Web Worker
 * that web/develop.js starts from the page "Develop" (shipped as assets/runner.js): a module
 * worker, because Pyodide 314 runs in no other (DEVELOPMENT_PLAN.md §33). Under Node it is the
 * command line the tests use:
 *
 *   node web/runner.js --pyodide DIR --harness FILE --torch FILE --data FILE
 *                      --header LINE [--package NAME]... [--out DIR] MODEL.py
 *
 * Both do the same thing with the same lines: load Pyodide's packages and the PyTorch wheel,
 * put the model and the competition's pictures into one directory, and let web/harness.py call
 * train() and predict(). What a model gets and what it has to return is said there, in Python,
 * and nowhere in this file.
 *
 * What this file does not do:
 * - It loads nothing from another server. In the browser the worker's CSP sees to that
 *   (connect-src 'self'); here, only the packages named in the job are ever loaded, and those
 *   lie next to Pyodide. An import of anything else fails as it would without a network.
 * - It decides nothing about the predictions. Whether submission.csv is a valid file says
 *   tools/validate.js on the page and the service after it, as for a file made anywhere else.
 * - It proves nothing. A file made here looks like the output of the code next to it, and it
 *   is made on a machine we do not control (§15.2).
 */
'use strict';

(function () {
  var WORK = '/work';
  var LIB = '/lib/compete';
  // What a run may say before the page stops listening: a loop that prints must not fill the tab.
  var LOG_LINES_MAX = 400;
  var ENVIRONMENT = { HOME: '/home/pyodide' };

  var CALL = [
    'import os, sys',
    'os.chdir(work)',
    'sys.path[:0] = [work, lib]',
    'import harness',
    'result = harness.run(module, data, out, header, phase)',
  ].join('\n');

  /*
   * job: { model: {name, bytes}, data: {name, bytes}, harness: bytes, torch: where the wheel
   *        lies (an address in the browser, a path under Node), packages: [name],
   *        header: 'index,class', output: {name, max} }
   * say(kind, line): 'out' and 'err' for what the model prints, 'phase' with 'train' right
   *   before train() and 'predict' right before predict() (web/harness.py, §53).
   * Resolves to { ok: true, files: {name: bytes}, versions, seconds } or, when the model did
   * not get to its predictions, { ok: false, kind, ... } as web/harness.py says it: 'error'
   * with the traceback as detail, 'exit' with the status, or how the interface was not kept
   * ('missing', 'type', 'shape', 'dtype') with what was found. 'toolarge' is this file's own.
   */
  async function run(pyodide, job, say) {
    var started = Date.now();
    var lines = 0;
    function listen(kind) {
      return { batched: function (line) { lines += 1; if (lines <= LOG_LINES_MAX) say(kind, line); } };
    }
    pyodide.setStdout(listen('out'));
    pyodide.setStderr(listen('err'));

    // Pyodide reports a package it could not load and goes on; here that ends the run, before a
    // model meets a half-loaded torch and is blamed for it.
    var broken = [];
    var loading = { messageCallback: function () {}, errorCallback: function (line) { broken.push(line); } };
    await pyodide.loadPackage(job.packages.concat([job.torch]), loading);
    if (broken.length) throw new Error(broken.join('\n'));
    pyodide.FS.mkdirTree(WORK);
    pyodide.FS.mkdirTree(LIB);
    pyodide.FS.writeFile(LIB + '/harness.py', job.harness);
    // The model first, the pictures over it: they are the competition's, whatever a file of
    // the same name would hold.
    pyodide.FS.writeFile(WORK + '/' + job.model.name, job.model.bytes);
    pyodide.FS.writeFile(WORK + '/' + job.data.name, job.data.bytes);

    var scope = pyodide.toPy({
      work: WORK,
      lib: LIB,
      module: job.model.name.replace(/\.py$/, ''),
      data: job.data.name,
      out: job.output.name,
      header: job.header,
      phase: function (name) { say('phase', String(name)); },
    });
    await pyodide.runPythonAsync(CALL, { globals: scope });
    var answer = scope.get('result');
    var result = answer.toJs({ dict_converter: Object.fromEntries });
    answer.destroy();
    scope.destroy();
    if (!result.ok) return result;

    var path = WORK + '/' + job.output.name;
    if (pyodide.FS.stat(path).size > job.output.max) return { ok: false, kind: 'toolarge' };
    var files = {};
    files[job.output.name] = pyodide.FS.readFile(path);
    result.versions.pyodide = pyodide.version;
    return { ok: true, files: files, versions: result.versions, seconds: (Date.now() - started) / 1000 };
  }

  // ---- the browser's shell: a Web Worker, one job in its life ----
  // Started with { type: 'module' }: this file has no import of its own, but Pyodide's loader
  // is a module, and it refuses to run where importScripts() works.
  if (typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope) {
    self.onmessage = function (event) {
      var job = event.data;
      function post(kind, value) { self.postMessage({ kind: kind, value: value }); }
      function fetched(url, priority) {
        return fetch(url, priority ? { priority: priority } : undefined).then(function (response) {
          if (!response.ok) throw new Error('could not load ' + url);
          return response.arrayBuffer();
        }).then(function (buffer) { return new Uint8Array(buffer); });
      }
      // The pictures and the harness travel while the interpreter starts; Pyodide fetches the wheels.
      // The pictures are wanted last, after numpy and torch: they wait behind the interpreter
      // (DEVELOPMENT_PLAN.md §42.3 Nr. 28; a browser that knows no priority ignores it).
      var parts = Promise.all([fetched(job.data.url, 'low'), fetched(job.harness)]);
      // Where Pyodide lies, as a whole address: it joins the names of packages to it as it is.
      var home = new URL(job.pyodide, self.location.href).href;
      import(home + 'pyodide.mjs').then(function (loader) {
        // Packages from where Pyodide itself lies, said aloud: its own fallback for them is a CDN.
        return loader.loadPyodide({ indexURL: home, packageBaseUrl: home, env: ENVIRONMENT });
      }).then(function (pyodide) {
        return parts.then(function (loaded) {
          post('state', 'running');
          return run(pyodide, {
            model: job.model,
            data: { name: job.data.name, bytes: loaded[0] },
            harness: loaded[1],
            torch: new URL(job.torch, self.location.href).href,
            packages: job.packages,
            header: job.header,
            output: job.output,
          }, post);
        });
      }).then(
        function (result) { post('done', result); },
        function (error) { post('failed', String((error && error.message) || error)); }
      );
    };
  }

  // ---- Node's shell: the command line ----
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { run: run };

    var cli = async function (args) {
      var fs = require('node:fs');
      var path = require('node:path');
      var options = { packages: [], out: '.', rest: [] };
      var named = { '--pyodide': 'pyodide', '--harness': 'harness', '--torch': 'torch',
        '--data': 'data', '--header': 'header', '--out': 'out' };
      for (var i = 0; i < args.length; i += 1) {
        if (named[args[i]]) options[named[args[i]]] = args[++i];
        else if (args[i] === '--package') options.packages.push(args[++i]);
        else options.rest.push(args[i]);
      }
      var needed = ['pyodide', 'harness', 'torch', 'data', 'header'];
      if (options.rest.length !== 1 || needed.some(function (name) { return !options[name]; })) {
        process.stderr.write('usage: node runner.js --pyodide DIR --harness FILE --torch FILE ' +
          '--data FILE --header LINE [--package NAME]... [--out DIR] MODEL.py\n');
        return 2;
      }
      var read = function (file) { return new Uint8Array(fs.readFileSync(file)); };
      var home = path.resolve(options.pyodide) + path.sep;
      // packageBaseUrl: without it, a package missing from this directory would be fetched from a CDN.
      var loader = await import(require('node:url').pathToFileURL(home + 'pyodide.mjs').href);
      var pyodide = await loader.loadPyodide({ indexURL: home, packageBaseUrl: home, env: ENVIRONMENT });
      var result = await run(pyodide, {
        model: { name: path.basename(options.rest[0]), bytes: read(options.rest[0]) },
        data: { name: path.basename(options.data), bytes: read(options.data) },
        harness: read(options.harness),
        torch: path.resolve(options.torch),
        packages: options.packages,
        header: options.header,
        output: { name: 'submission.csv', max: Infinity },
      }, function (kind, line) {
        // A phase is the runner's own line, never the model's: a test can read the order.
        if (kind === 'phase') return process.stderr.write('runner: phase ' + line + '\n');
        (kind === 'out' ? process.stdout : process.stderr).write(line + '\n');
      });
      if (!result.ok) {
        if (result.kind === 'error') process.stderr.write(result.detail);
        // One line a test can read: how the run ended, with what the harness found.
        process.stderr.write('runner: ' + JSON.stringify(result, function (key, value) {
          return key === 'detail' && result.kind === 'error' ? undefined : value;
        }) + '\n');
        return 1;
      }
      Object.keys(result.files).forEach(function (name) {
        fs.writeFileSync(path.join(options.out, name), result.files[name]);
      });
      process.stderr.write('runner: ' + JSON.stringify({ ok: true, versions: result.versions, wrote: Object.keys(result.files) }) + '\n');
      return 0;
    };

    if (require.main === module) {
      cli(process.argv.slice(2)).then(
        function (code) { process.exit(code); },
        function (error) { process.stderr.write('runner: ' + String((error && error.message) || error) + '\n'); process.exit(1); }
      );
    }
  }
})();
