/*
 * browse.js - pages through a competition's published pictures on its data page
 * (DEVELOPMENT_PLAN.md §32).
 *
 * One core with two shells, like tools/validate.js. The core reads the very file the
 * participants download: a NumPy archive, which is a ZIP file with one .npy file for each
 * array. In the browser this file draws the pictures from it (shipped as assets/browse.js);
 * under Node it only hands out the reader, for the tests:
 *
 *   require('./web/browse.js').read(bytes)  ->  Promise of { name: { shape, values } }
 *
 * What this file does not do:
 * - It has no word of its own. Everything it says is a data-* attribute of #browse, written
 *   there from the catalogue (data_page() in tools/sitelib.py).
 * - It loads nothing but the one file the page names, from the page's own origin, and only
 *   when the visitor asks for it: the file weighs megabytes.
 * - It sends nothing anywhere.
 */
'use strict';

(function () {
  // ---- the core: a NumPy archive as arrays ----

  // What went wrong, by the name of the sentence the page has for it, and what it came from:
  // the page shows only the kind, the console of somebody looking finds the cause (§42.3 Nr. 25).
  function Stop(kind, what, cause) {
    var error = cause === undefined ? new Error(what) : new Error(what, { cause: cause });
    error.kind = kind;
    return error;
  }

  var TYPES = {
    '|u1': Uint8Array, '|i1': Int8Array, '|b1': Uint8Array,
    '<u2': Uint16Array, '<i2': Int16Array,
    '<u4': Uint32Array, '<i4': Int32Array,
    '<f4': Float32Array, '<f8': Float64Array,
    // Read as they lie and made numbers below (numbers()): labels of a challenge may be whole
    // numbers of 64 bits or values of 16 (DEVELOPMENT_PLAN.md §47.2).
    '<i8': BigInt64Array, '<f2': Uint16Array,
  };

  // A float16 as the number it is.
  function half(bits) {
    var sign = bits & 0x8000 ? -1 : 1;
    var exponent = (bits >> 10) & 0x1f;
    var fraction = bits & 0x3ff;
    if (exponent === 0) return sign * fraction * Math.pow(2, -24);
    if (exponent === 31) return fraction ? NaN : sign * Infinity;
    return sign * (1 + fraction / 1024) * Math.pow(2, exponent - 15);
  }

  // The values of an array as numbers: what BigInt64Array and float16 hold is made one.
  function numbers(descr, values) {
    if (descr === '<i8') return Float64Array.from(values, Number);
    if (descr === '<f2') return Float32Array.from(values, half);
    return values;
  }

  function ascii(bytes, start, length) {
    var text = '';
    for (var i = start; i < start + length; i += 1) text += String.fromCharCode(bytes[i]);
    return text;
  }

  // The files in a ZIP archive: name -> { method, start, packed, size }, read from its central
  // directory. NumPy writes no ZIP64 fields there for arrays below four gigabytes.
  function entries(bytes) {
    var view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    var end = -1;
    var lowest = Math.max(0, bytes.length - 22 - 65535);
    for (var seek = bytes.length - 22; seek >= lowest; seek -= 1) {
      if (view.getUint32(seek, true) === 0x06054b50) { end = seek; break; }
    }
    if (end < 0) throw Stop('broken', 'no ZIP archive');
    var count = view.getUint16(end + 10, true);
    var at = view.getUint32(end + 16, true);
    if (count === 0xffff || at === 0xffffffff) throw Stop('broken', 'a ZIP64 archive');
    var found = {};
    for (var i = 0; i < count; i += 1) {
      if (at + 46 > bytes.length || view.getUint32(at, true) !== 0x02014b50) {
        throw Stop('broken', 'the central directory ends early');
      }
      var packed = view.getUint32(at + 20, true);
      var size = view.getUint32(at + 24, true);
      var nameLength = view.getUint16(at + 28, true);
      var local = view.getUint32(at + 42, true);
      if (packed === 0xffffffff || size === 0xffffffff || local === 0xffffffff) {
        throw Stop('broken', 'a ZIP64 entry');
      }
      if (local + 30 > bytes.length || view.getUint32(local, true) !== 0x04034b50) {
        throw Stop('broken', 'an entry without its header');
      }
      // The local header has a name and an extra field of its own length before the data.
      var start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      if (start + packed > bytes.length) throw Stop('broken', 'an entry runs past the end');
      found[ascii(bytes, at + 46, nameLength)] = {
        method: view.getUint16(at + 10, true), start: start, packed: packed, size: size,
      };
      at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
    }
    return found;
  }

  // One deflated entry, unpacked. The browser's own DecompressionStream does it; Node before
  // 20.12 has none for raw deflate, and there (the tests) its zlib does.
  function inflate(packed, size) {
    var stream = null;
    if (typeof DecompressionStream === 'function') {
      try {
        stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      } catch (error) {
        stream = null;
      }
    }
    var whole;
    if (stream) {
      whole = new Response(stream).arrayBuffer().then(
        function (buffer) { return new Uint8Array(buffer); },
        function (cause) { throw Stop('broken', 'an entry does not unpack', cause); }
      );
    } else if (typeof require === 'function' && typeof process === 'object') {
      whole = new Promise(function (resolve) {
        resolve(new Uint8Array(require('node:zlib').inflateRawSync(packed)));
      }).catch(function (cause) { throw Stop('broken', 'an entry does not unpack', cause); });
    } else {
      return Promise.reject(Stop('unsupported', 'no way to unpack raw deflate'));
    }
    return whole.then(function (bytes) {
      if (bytes.length !== size) throw Stop('broken', 'an entry of another size than announced');
      return bytes;
    });
  }

  // One .npy file as { shape, values }: a typed array over the numbers, in C order.
  function array(bytes) {
    if (bytes.length < 12 || bytes[0] !== 0x93 || ascii(bytes, 1, 5) !== 'NUMPY') {
      throw Stop('broken', 'no .npy file');
    }
    var view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    var first = bytes[6] === 1;
    var length = first ? view.getUint16(8, true) : view.getUint32(8, true);
    var begin = first ? 10 : 12;
    if (begin + length > bytes.length) throw Stop('broken', 'a .npy header runs past the end');
    var header = ascii(bytes, begin, length);
    var descr = /'descr':\s*'([^']*)'/.exec(header);
    var order = /'fortran_order':\s*(True|False)/.exec(header);
    var shape = /'shape':\s*\(([^)]*)\)/.exec(header);
    if (!descr || !order || !shape || order[1] !== 'False') throw Stop('broken', 'a .npy header');
    var Type = TYPES[descr[1]];
    if (!Type) throw Stop('broken', 'a .npy type this reader does not know');
    var dims = shape[1].split(',').map(function (part) { return part.trim(); })
      .filter(Boolean).map(Number);
    var count = dims.reduce(function (product, n) { return product * n; }, 1);
    var data = bytes.subarray(begin + length);
    if (dims.some(isNaN) || data.length !== count * Type.BYTES_PER_ELEMENT) {
      throw Stop('broken', 'a .npy file of another size than its shape');
    }
    // Bytes are read where they lie; wider numbers are copied, so that they are aligned.
    var values = Type.BYTES_PER_ELEMENT === 1
      ? new Type(data.buffer, data.byteOffset, data.length)
      : new Type(data.buffer.slice(data.byteOffset, data.byteOffset + data.length));
    return { shape: dims, values: numbers(descr[1], values) };
  }

  // bytes: the archive as a Uint8Array. Resolves to { name: { shape, values } } for every
  // array in it; rejects with an error whose .kind is 'broken' or 'unsupported'.
  function read(bytes) {
    var listed;
    try {
      listed = entries(bytes);
    } catch (error) {
      return Promise.reject(error);
    }
    var names = Object.keys(listed).filter(function (name) { return /\.npy$/.test(name); });
    return Promise.all(names.map(function (name) {
      var entry = listed[name];
      var packed = bytes.subarray(entry.start, entry.start + entry.packed);
      if (entry.method === 0) return Promise.resolve(packed).then(array);
      if (entry.method === 8) return inflate(packed, entry.size).then(array);
      return Promise.reject(Stop('broken', 'an entry packed in an unknown way'));
    })).then(function (arrays) {
      var found = {};
      names.forEach(function (name, i) { found[name.replace(/\.npy$/, '')] = arrays[i]; });
      return found;
    });
  }

  // ---- Node's shell: the reader, for the tests ----
  if (typeof module !== 'undefined' && module.exports) module.exports = { read: read };

  // ---- the browser's shell: the data page ----
  if (typeof document === 'undefined') return;
  var root = document.getElementById('browse');
  if (!root) return;
  var said = root.dataset;
  var load = document.getElementById('browse-load');
  var state = document.getElementById('browse-state');
  // How far the file is. The sentence above it says once that it loads; the bar does the
  // counting, so a screen reader is not told every piece that arrives (§42.3 Nr. 6).
  var bar = document.getElementById('browse-progress');
  var tools = document.getElementById('browse-tools');
  var which = document.getElementById('browse-set');
  var byClass = document.getElementById('browse-class'); // absent where nothing is classified
  var jump = document.getElementById('browse-jump');
  var back = document.getElementById('browse-prev');
  var on = document.getElementById('browse-next');
  var where = document.getElementById('browse-where');
  var grid = document.getElementById('browse-grid');
  var legends = {
    train: document.getElementById('browse-legend-train'),
    test: document.getElementById('browse-legend-test'),
  };
  var PAGE = Number(said.page);
  var names = JSON.parse(said.names);
  var sets = null;  // { train: {...}, test: {...} } once the file is read
  var listed = [];  // the indices that pass the filter, in the order of the file
  var first = 0;    // where in `listed` the page begins

  function fill(template, values) {
    return template.replace(/\{(\w+)\}/g, function (all, key) {
      return key in values ? String(values[key]) : all;
    });
  }

  function megabytes(bytes) {
    return (bytes / 1e6).toFixed(1).replace('.', said.decimal);
  }

  // The file, with a word on how far it is: it is the one large thing on this page.
  function fetched(url, progress) {
    return fetch(url).then(function (response) {
      if (!response.ok) throw Stop('failed', 'the server did not hand out the file');
      if (!response.body || !response.body.getReader) {
        return response.arrayBuffer().then(function (buffer) { return new Uint8Array(buffer); });
      }
      var reader = response.body.getReader();
      var parts = [];
      var total = 0;
      function pump() {
        return reader.read().then(function (step) {
          if (!step.done) {
            parts.push(step.value);
            total += step.value.length;
            progress(total);
            return pump();
          }
          var whole = new Uint8Array(total);
          var at = 0;
          parts.forEach(function (part) { whole.set(part, at); at += part.length; });
          return whole;
        });
      }
      return pump();
    });
  }

  // The three arrays as the two sets the page shows. Pictures are bytes of grey, n of them,
  // each height x width; anything else is not the file this page was built for.
  function shaped(arrays) {
    var x = arrays[said.xTrain];
    var y = arrays[said.yTrain];
    var t = arrays[said.xTest];
    var pictures = function (a) {
      return a && a.shape.length === 3 && a.values instanceof Uint8Array;
    };
    if (!pictures(x) || !pictures(t) || !y || y.shape.length < 1 || y.shape.length > 2 ||
        y.shape[0] !== x.shape[0]) {
      throw Stop('broken', 'not the arrays of this competition');
    }
    // Labels in rows (an inclusive classification, or several values): their width.
    var row = y.shape.length === 2 ? y.shape[1] : 1;
    return {
      train: { grey: x.values, labels: y.values, row: row, n: x.shape[0], height: x.shape[1], width: x.shape[2] },
      test: { grey: t.values, labels: null, row: 1, n: t.shape[0], height: t.shape[1], width: t.shape[2] },
    };
  }

  // One picture with its index and, where there is one, its label. A button: a click enlarges it.
  function cell(set, index) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'pic';
    button.dataset.index = String(index);
    button.setAttribute('aria-pressed', 'false');
    var canvas = document.createElement('canvas');
    canvas.width = set.width;
    canvas.height = set.height;
    var size = set.width * set.height;
    var image = new ImageData(set.width, set.height);
    for (var p = 0; p < size; p += 1) {
      var grey = set.grey[index * size + p];
      image.data[4 * p] = grey;
      image.data[4 * p + 1] = grey;
      image.data[4 * p + 2] = grey;
      image.data[4 * p + 3] = 255;
    }
    canvas.getContext('2d').putImageData(image, 0, 0);
    button.appendChild(canvas);
    var number = document.createElement('span');
    number.className = 'index';
    number.textContent = String(index);
    button.appendChild(number);
    var called = fill(said.picture, { index: index });
    if (set.labels) {
      var label = document.createElement('span');
      label.className = 'label';
      if (set.row === 1) {
        var cls = set.labels[index];
        label.textContent = String(cls);
        if (names[cls] !== undefined) {
          called = fill(said.pictureClass, { index: index, cls: cls, name: names[cls] });
        }
      } else {
        // A row: in a classification of classes each there or not, the classes it has.
        var values = Array.prototype.slice.call(set.labels, index * set.row, (index + 1) * set.row);
        var has = values.map(function (value, at) { return value ? at : -1; })
          .filter(function (at) { return at >= 0; });
        label.textContent = names.length ? has.join(',') || '–' : values.join(', ');
      }
      button.appendChild(label);
    }
    // Its name, for a screen reader. No tooltip: one appears only under a mouse (§42.3 Nr. 22).
    button.setAttribute('aria-label', called);
    button.addEventListener('click', function () {
      button.setAttribute('aria-pressed', String(button.getAttribute('aria-pressed') !== 'true'));
    });
    return button;
  }

  function draw() {
    var set = sets[which.value];
    var shown = listed.slice(first, first + PAGE);
    grid.replaceChildren.apply(grid, shown.map(function (index) { return cell(set, index); }));
    // At the end of the way the button stays where it is and does nothing: one that is
    // disabled while it has the focus drops it, and the keyboard is back at the top (§42.3 Nr. 5).
    back.setAttribute('aria-disabled', String(first === 0));
    on.setAttribute('aria-disabled', String(first + PAGE >= listed.length));
    where.textContent = shown.length
      ? fill(said.where, {
        page: first / PAGE + 1, pages: Math.ceil(listed.length / PAGE), n: listed.length,
      })
      : said.none;
  }

  // The set or the class changed: which pictures there are to show, from the first one.
  function choose() {
    var set = sets[which.value];
    if (byClass) byClass.disabled = !set.labels;
    var only = byClass && set.labels && byClass.value !== '' ? Number(byClass.value) : null;
    listed = [];
    for (var i = 0; i < set.n; i += 1) {
      // A class of its own, or one the row has.
      var kept = only === null || (set.row === 1 ? set.labels[i] === only : set.labels[i * set.row + only]);
      if (kept) listed.push(i);
    }
    legends.train.hidden = which.value !== 'train';
    legends.test.hidden = which.value !== 'test';
    jump.max = String(set.n - 1);
    jump.value = '';
    first = 0;
    draw();
  }

  // To the page with the picture of this index, or with the next one that passes the filter.
  function seek() {
    var wanted = Number(jump.value);
    if (jump.value === '' || !Number.isInteger(wanted) || wanted < 0) return;
    var place = listed.findIndex(function (index) { return index >= wanted; });
    if (place < 0) place = listed.length - 1;
    if (place < 0) return;
    first = Math.floor(place / PAGE) * PAGE;
    draw();
    var found = grid.querySelector('[data-index="' + listed[place] + '"]');
    if (found) found.focus();
  }

  load.addEventListener('click', function () {
    // While the file comes, the button does nothing and keeps the focus. It goes away once
    // the pictures are there; where it had the focus, the first control of the browser takes
    // it, and the keyboard stays where the visitor is.
    if (load.getAttribute('aria-disabled') === 'true') return;
    var focused = document.activeElement === load;
    load.setAttribute('aria-disabled', 'true');
    var size = bar ? Number(bar.max) : 0;
    state.textContent = fill(said.loading, { mb: megabytes(size) });
    if (bar) { bar.value = 0; bar.hidden = false; }
    fetched(said.url, function (total) {
      if (!bar) return;
      if (total > bar.max) bar.max = total;
      bar.value = total;
    }).then(function (bytes) {
      if (bar) bar.hidden = true;
      state.textContent = said.unpacking;
      return read(bytes);
    }).then(function (arrays) {
      sets = shaped(arrays);
      state.textContent = '';
      load.hidden = true;
      tools.hidden = false;
      choose();
      if (focused) which.focus();
    }).catch(function (error) {
      if (bar) bar.hidden = true;
      load.setAttribute('aria-disabled', 'false');
      var kind = error && error.kind;
      state.textContent = kind === 'broken' || kind === 'unsupported' ? said[kind] : said.failed;
    });
  });
  which.addEventListener('change', choose);
  if (byClass) byClass.addEventListener('change', choose);
  function usable(button) { return button.getAttribute('aria-disabled') !== 'true'; }
  back.addEventListener('click', function () {
    if (usable(back)) { first = Math.max(0, first - PAGE); draw(); }
  });
  on.addEventListener('click', function () {
    if (usable(on)) { first += PAGE; draw(); }
  });
  jump.addEventListener('change', seek);
  jump.addEventListener('keydown', function (event) {
    // Not the Enter that ends a word an input method is still composing (§42.3 Nr. 18).
    if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      seek();
    }
  });

  // Until here the block is hidden: a page whose script did not run shows no dead button.
  root.hidden = false;
})();
