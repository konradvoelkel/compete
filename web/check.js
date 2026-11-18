/*
 * check.js - the browser shell of tools/validate.js (DEVELOPMENT_PLAN.md §18.1).
 *
 * Reads the bytes of the chosen file and validates them here, in the browser: nothing is
 * uploaded. (The bytes and not File.text(): that one replaces what is not UTF-8 instead of
 * saying so, and the contract asks for UTF-8.) The checking itself is not repeated in this
 * file -- it calls the one core that the command line calls too, so there is no second
 * definition of "valid" (§13.6). The contract the file is checked against comes from the
 * page, which the build wrote from the competition's own (DEVELOPMENT_PLAN.md §25).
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
  var contract = {
    rows: parseInt(text('rows'), 10) || 0,
    column: text('column'),
    classes: parseInt(text('classes'), 10) || 0,
  };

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

  function show(file, buffer) {
    var result = window.CompeteValidator.validateBytes(new Uint8Array(buffer), contract, { fileName: file.name });
    clear();
    var bad = result.errors.length;
    line('verdict ' + (bad ? 'bad' : 'ok'),
      bad ? text('bad').replace('{n}', String(bad)) : text('ok'));
    line('checked', text('file').replace('{name}', file.name));
    // On the submit page only: what an error means for somebody about to send the file.
    if (bad && text('badnote')) line('note', text('badnote'));
    messageList(result.errors, '[ERROR]', 'errors');
    messageList(result.warnings, '[WARNING]', 'warnings');
  }

  input.addEventListener('change', function () {
    var file = input.files && input.files[0];
    // No file any more (the dialog was cancelled, or the code that made it changed on the page "Develop"): the
    // verdict on the last one says nothing about what would be sent now.
    clear();
    if (!file) return;
    line('note', text('reading'));
    file.arrayBuffer()
      .then(function (buffer) { show(file, buffer); })
      .catch(function () {
        clear();
        line('verdict bad', text('unreadable'));
      });
  });
})();
