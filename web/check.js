/*
 * check.js - the browser shell of tools/validate.js (DEVELOPMENT_PLAN.md §18.1).
 *
 * Reads the chosen file with File.text() and validates it here, in the browser: nothing is
 * uploaded. The checking itself is not repeated in this file -- it calls the one core that
 * the command line calls too, so there is no second definition of "valid" (§13.6).
 *
 * No text of its own: every word it shows comes from data-* attributes that tools/sitelib.py
 * fills from STRINGS, so the catalogue stays the only place with visible text (CLAUDE.md,
 * "Was beisst" 7). The validator's own messages are English (DEVELOPMENT_PLAN.md §1.8, §18.4).
 *
 * Never innerHTML: a file name and a validator message are untrusted input, and innerHTML in
 * a "static" page is how XSS gets in (PLAYBOOK, bb 743f986, hai 80b30ce and 08cc6bf).
 */
'use strict';

(function () {
  var box = document.getElementById('check');
  if (!box) return;
  var input = document.getElementById('csv');
  var out = document.getElementById('result');
  if (!input || !out) return;

  var text = function (key) { return box.getAttribute('data-' + key) || ''; };
  var sampleUrl = text('sample');
  var rows = parseInt(text('rows'), 10) || 0;
  var ids = null;      // the test ids, once fetched
  var idsFailed = false;

  function clear() {
    while (out.firstChild) out.removeChild(out.firstChild);
  }

  function line(className, content) {
    var p = document.createElement('p');
    p.className = className;
    p.textContent = content;
    out.appendChild(p);
    return p;
  }

  function messageList(items, marker, kind) {
    if (!items.length) return;
    var ul = document.createElement('ul');
    ul.className = 'msgs ' + kind;
    items.forEach(function (item) {
      var li = document.createElement('li');
      var tag = document.createElement('strong');
      tag.textContent = marker;
      li.appendChild(tag);
      li.appendChild(document.createTextNode(' ' + item.msg));
      if (item.hint) {
        var hint = document.createElement('span');
        hint.className = 'hint';
        hint.textContent = 'hint: ' + item.hint;
        li.appendChild(document.createElement('br'));
        li.appendChild(hint);
      }
      ul.appendChild(li);
    });
    out.appendChild(ul);
  }

  /** Fetch the public sample submission once; its ids are what a submission is checked against. */
  function loadIds() {
    if (ids || idsFailed || !sampleUrl) return Promise.resolve();
    return fetch(sampleUrl)
      .then(function (r) {
        if (!r.ok) throw new Error(String(r.status));
        return r.text();
      })
      .then(function (body) { ids = window.CompeteValidator.idsFromText(body); })
      .catch(function () { idsFailed = true; });
  }

  function show(file, body) {
    var result = window.CompeteValidator.validateText(body, {
      fileName: file.name,
      expectedIds: ids,
      rows: rows,
      sampleName: ids ? sampleUrl : null,
    });
    clear();
    var bad = result.errors.length;
    line('verdict ' + (bad ? 'bad' : 'ok'),
      bad ? text('bad').replace('{n}', String(bad)) : text('ok'));
    line('checked', text('file').replace('{name}', file.name));
    if (idsFailed) line('note', text('nosample'));
    // On the submit page only: what an error means for somebody about to send the file.
    if (bad && text('badnote')) line('note', text('badnote'));
    messageList(result.errors, '[ERROR]', 'errors');
    messageList(result.warnings, '[WARNING]', 'warnings');
  }

  input.addEventListener('change', function () {
    var file = input.files && input.files[0];
    if (!file) return;
    clear();
    line('note', text('reading'));
    loadIds()
      .then(function () { return file.text(); })
      .then(function (body) { show(file, body); })
      .catch(function () {
        clear();
        line('verdict bad', text('unreadable'));
      });
  });
})();
