/*
 * runner.js - runs a participant's Python in Pyodide and hands back the files it wrote
 * (DEVELOPMENT_PLAN.md §26, variant B of submitting: the predictions are made in the browser,
 * from the code that is handed in).
 *
 * One core with two shells, like tools/validate.js. In the browser this file is a Web Worker
 * that web/run.js starts from the submit page (shipped as assets/runner.js). Under Node it is
 * the command line the tests use:
 *
 *   node web/runner.js --pyodide DIR [--data FILE]... [--package NAME]... [--out DIR] ENTRY [FILE]...
 *
 * Both do the same thing with the same lines: put the code and the competition's data into one
 * directory, run ENTRY there as a program, and read back what it wrote by the names asked for.
 *
 * What this file does not do:
 * - It loads nothing from another server. In the browser the page's CSP sees to that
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
  // What a run may say before the page stops listening: a loop that prints must not fill the tab.
  var LOG_LINES_MAX = 400;

  // The entry file as a program, in the directory with the files. A traceback names only the
  // participant's own files: the frames of runpy and of this wrapper say nothing to them.
  var PROGRAM = [
    'import os, runpy, sys, traceback',
    'os.chdir(work)',
    'sys.path.insert(0, work)',
    'sys.argv = [entry]',
    'status, failure = None, None',
    'try:',
    '    runpy.run_path(work + "/" + entry, run_name="__main__")',
    'except SystemExit as stop:',
    '    status = stop.code',
    'except BaseException as error:',
    '    own = [f for f in traceback.extract_tb(error.__traceback__) if f.filename.startswith(work + "/")]',
    '    failure = "".join(["Traceback (most recent call last):\\n", *traceback.format_list(own),',
    '                       *traceback.format_exception_only(error)])',
  ].join('\n');

  var VERSIONS = [
    'import sys',
    'from importlib.metadata import version',
    'found = {"python": sys.version.split()[0], **{name: version(name) for name in packages}}',
  ].join('\n');

  function text(bytes) {
    return new TextDecoder('utf-8').decode(bytes);
  }

  // The packages of *allowed* that the Python files import. A package's name is taken to be
  // the name it is imported by, which holds for numpy; one for which it does not needs a map.
  function wanted(pyodide, files, allowed) {
    var find = pyodide.pyimport('pyodide.code').find_imports;
    var names = {};
    files.forEach(function (file) {
      if (!/\.py$/.test(file.name)) return;
      var found = find(text(file.bytes));
      found.toJs().forEach(function (name) { names[name] = true; });
      found.destroy();
    });
    return allowed.filter(function (name) { return names[name]; });
  }

  /*
   * job: { entry, files: [{name, bytes}], data: [{name, bytes}], packages: [name],
   *        outputs: [{name, max}] }
   * say(kind, line): 'out' and 'err' for what the program prints.
   * Resolves to { ok, files: {name: bytes}, tooLarge: [name], versions, seconds } or, when the
   * program did not run to its end, { ok: false, kind: 'error' | 'exit', detail }.
   */
  async function run(pyodide, job, say) {
    var started = Date.now();
    var lines = 0;
    function listen(kind) {
      return { batched: function (line) { lines += 1; if (lines <= LOG_LINES_MAX) say(kind, line); } };
    }
    pyodide.setStdout(listen('out'));
    pyodide.setStderr(listen('err'));

    pyodide.FS.mkdirTree(WORK);
    // The code first, the data over it: the pictures are the competition's, whatever a file
    // of the same name among the code holds.
    job.files.concat(job.data).forEach(function (file) {
      pyodide.FS.writeFile(WORK + '/' + file.name, file.bytes);
    });

    var packages = wanted(pyodide, job.files, job.packages);
    if (packages.length) await pyodide.loadPackage(packages, { messageCallback: function () {} });

    var scope = pyodide.toPy({ work: WORK, entry: job.entry });
    await pyodide.runPythonAsync(PROGRAM, { globals: scope });
    var status = scope.get('status');
    var failure = scope.get('failure');
    scope.destroy();
    if (failure) return { ok: false, kind: 'error', detail: failure };
    if (status !== undefined && status !== null && status !== 0) {
      return { ok: false, kind: 'exit', detail: String(status) };
    }

    var files = {};
    var tooLarge = [];
    job.outputs.forEach(function (output) {
      var path = WORK + '/' + output.name;
      var found = pyodide.FS.analyzePath(path);
      if (!found.exists || !pyodide.FS.isFile(found.object.mode)) return;
      if (pyodide.FS.stat(path).size > output.max) tooLarge.push(output.name);
      else files[output.name] = pyodide.FS.readFile(path);
    });

    var asked = pyodide.toPy({ packages: packages });
    pyodide.runPython(VERSIONS, { globals: asked });
    var versions = asked.get('found').toJs({ dict_converter: Object.fromEntries });
    asked.destroy();
    versions.pyodide = pyodide.version;
    return { ok: true, files: files, tooLarge: tooLarge, versions: versions, seconds: (Date.now() - started) / 1000 };
  }

  // ---- the browser's shell: a Web Worker, one job in its life ----
  if (typeof importScripts === 'function' && typeof self === 'object') {
    self.onmessage = function (event) {
      var job = event.data;
      function post(kind, value) { self.postMessage({ kind: kind, value: value }); }
      function fetched(file) {
        return fetch(file.url).then(function (response) {
          if (!response.ok) throw new Error('could not load ' + file.name);
          return response.arrayBuffer();
        }).then(function (buffer) { return { name: file.name, bytes: new Uint8Array(buffer) }; });
      }
      // The pictures travel while the interpreter starts.
      var data = Promise.all(job.data.map(fetched));
      Promise.resolve().then(function () {
        importScripts(job.pyodide + 'pyodide.js');
        return self.loadPyodide({ indexURL: job.pyodide });
      }).then(function (pyodide) {
        return data.then(function (files) {
          post('state', 'running');
          return run(pyodide, {
            entry: job.entry, files: job.files, data: files, packages: job.packages, outputs: job.outputs,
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
      var options = { data: [], packages: [], out: '.', rest: [] };
      for (var i = 0; i < args.length; i += 1) {
        if (args[i] === '--pyodide') options.pyodide = args[++i];
        else if (args[i] === '--data') options.data.push(args[++i]);
        else if (args[i] === '--package') options.packages.push(args[++i]);
        else if (args[i] === '--out') options.out = args[++i];
        else options.rest.push(args[i]);
      }
      if (!options.pyodide || !options.rest.length) {
        process.stderr.write(
          'usage: node runner.js --pyodide DIR [--data FILE]... [--package NAME]... [--out DIR] ENTRY [FILE]...\n');
        return 2;
      }
      var read = function (file) { return { name: path.basename(file), bytes: new Uint8Array(fs.readFileSync(file)) }; };
      var home = path.resolve(options.pyodide) + path.sep;
      var pyodide = await require(home + 'pyodide.js').loadPyodide({ indexURL: home });
      var result = await run(pyodide, {
        entry: path.basename(options.rest[0]),
        files: options.rest.map(read),
        data: options.data.map(read),
        packages: options.packages,
        outputs: [{ name: 'submission.csv', max: Infinity }, { name: 'margins.csv', max: Infinity }],
      }, function (kind, line) { (kind === 'out' ? process.stdout : process.stderr).write(line + '\n'); });
      if (!result.ok) {
        process.stderr.write(result.kind === 'exit' ? 'runner: exit status ' + result.detail + '\n' : result.detail);
        return 1;
      }
      Object.keys(result.files).forEach(function (name) {
        fs.writeFileSync(path.join(options.out, name), result.files[name]);
      });
      process.stderr.write('runner: ' + JSON.stringify({ versions: result.versions, wrote: Object.keys(result.files) }) + '\n');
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
