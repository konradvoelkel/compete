/*
 * handover.js - the submit page takes over what the page "Develop" made (DEVELOPMENT_PLAN.md
 * §27): the model's code, the predictions and the note on the environment.
 *
 * web/develop.js leaves the three in the browser's session storage when a run made a file the
 * check accepts. Here they are put into the form's own file fields, as if they had been
 * picked, so the form sends them like any other files and web/check.js checks the predictions
 * like any other file. Nothing is sent by this script; the form is sent by its own button.
 *
 * A file the visitor picks by hand afterwards is theirs, and the button next to the note
 * takes back everything that was put in.
 *
 * No text of its own (every word comes from data-* attributes, from STRINGS), never innerHTML.
 */
'use strict';

(function () {
  var box = document.getElementById('handover');
  var fields = {
    code: document.getElementById('code'),
    csv: document.getElementById('csv'),
    environment: document.getElementById('environment'),
  };
  if (!box || !fields.code || !fields.csv || !fields.environment) return;
  if (!window.DataTransfer || !window.File) return;

  var text = function (key) { return box.getAttribute('data-' + key) || ''; };
  var KEY = 'compete.' + text('slug') + '.handover';
  var given;
  try {
    given = JSON.parse(window.sessionStorage.getItem(KEY) || 'null');
  } catch (unreadable) {
    given = null;
  }
  if (!given || typeof given.code !== 'string' || typeof given.csv !== 'string') return;

  var files = [
    { input: fields.csv, name: text('csv'), content: given.csv, type: 'text/csv' },
    { input: fields.code, name: text('model'), content: given.code, type: 'text/x-python' },
  ];
  if (typeof given.environment === 'string') {
    files.push({ input: fields.environment, name: 'UMGEBUNG.md', content: given.environment, type: 'text/markdown' });
  }

  function set(input, name, content, type) {
    var chosen = new DataTransfer();
    if (name) chosen.items.add(new File([content], name, { type: type }));
    input.files = chosen.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  files.forEach(function (file) { set(file.input, file.name, file.content, file.type); });
  // The code sits among the optional fields: open them, so what will be sent is in sight.
  var fold = fields.code.closest('details');
  if (fold) fold.open = true;

  var note = document.createElement('p');
  note.className = 'note';
  note.textContent = text('note').replace('{files}', files.map(function (file) { return file.name; }).join(', ')) + ' ';
  var drop = document.createElement('button');
  drop.type = 'button';
  drop.textContent = text('drop');
  drop.addEventListener('click', function () {
    files.forEach(function (file) { set(file.input, '', '', ''); });
    try { window.sessionStorage.removeItem(KEY); } catch (refused) { /* nothing to remove then */ }
    box.hidden = true;
    // The button that had the focus is gone; the field that is empty now takes it (§42.3 Nr. 5).
    fields.csv.focus();
  });
  note.appendChild(drop);
  box.appendChild(note);
  box.hidden = false;
})();
