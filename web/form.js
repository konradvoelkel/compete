/*
 * form.js - the submit form says at a field what is missing, and it goes out once
 * (DEVELOPMENT_PLAN.md §42.3 Nr. 2, 14).
 *
 * Which field is wrong the stylesheet shows by itself: a required field the visitor left
 * empty matches :user-invalid, and the sentence under it appears. What a screen reader is told
 * does not follow the stylesheet, so this script keeps the two together, after the pattern of
 * Modern Web Guidance (forms/validate-input-after-interaction, at 64a6d70): aria-invalid says
 * what :user-invalid shows, the sentence is named as the field's description only while it is
 * shown, and an error that appears on leaving a field is said once, a moment later, through
 * one polite region. After a failed submit the browser moves to the first such field, and its
 * description says it. An aria-invalid this script did not set (web/check.js marks a file
 * the check refused) is left alone.
 *
 * Sent, the button is out of reach until the page is shown again: every request counts against
 * the day's submissions of the team name (tools/rules.py), a second click would cost one.
 *
 * No text of its own (the sentences are the page's, from STRINGS), never innerHTML.
 */
'use strict';

(function () {
  var form = document.querySelector('form.submit');
  if (!form) return;
  var button = form.querySelector('button[type="submit"]');

  // ---- what is said, once ----

  var region = document.createElement('div');
  region.className = 'unseen';
  region.setAttribute('aria-live', 'polite');
  form.appendChild(region);
  var timer = 0;
  var said = null;

  // Text as it is read: what is hidden from a screen reader (the * behind a label) left out.
  function spoken(node) {
    var copy = node.cloneNode(true);
    Array.prototype.forEach.call(copy.querySelectorAll('[aria-hidden="true"]'), function (hidden) {
      hidden.remove();
    });
    return copy.textContent.replace(/\s+/g, ' ').trim();
  }

  function announce(field) {
    var error = document.getElementById(field.dataset.error);
    if (!error) return;
    var label = field.labels && field.labels[0] ? spoken(field.labels[0]) + ': ' : '';
    window.clearTimeout(timer);
    region.textContent = '';
    said = field;
    // After the field that takes the focus next has been read.
    timer = window.setTimeout(function () { region.textContent = label + spoken(error); }, 500);
  }

  // ---- the state of a field ----

  // The sentence is part of the description only while it shows: a hidden one would be read.
  function link(field, shown) {
    var id = field.dataset.error;
    var ids = (field.getAttribute('aria-describedby') || '').split(/\s+/).filter(function (one) {
      return one && one !== id;
    });
    if (shown) ids.push(id);
    if (ids.length) field.setAttribute('aria-describedby', ids.join(' '));
    else field.removeAttribute('aria-describedby');
  }

  var flagged = new WeakSet();
  var announced = new WeakSet();
  function sync(field, loud) {
    if (!field || !field.dataset || !field.dataset.error) return;
    if (field.matches(':user-invalid')) {
      if (loud && !announced.has(field)) {
        announce(field);
        announced.add(field);
      }
      field.setAttribute('aria-invalid', 'true');
      link(field, true);
      flagged.add(field);
    } else if (flagged.has(field) || field.getAttribute('aria-invalid') !== 'true') {
      field.setAttribute('aria-invalid', 'false');
      link(field, false);
      flagged.delete(field);
      announced.delete(field);
      if (said === field) {
        window.clearTimeout(timer);
        region.textContent = '';
      }
    }
  }

  form.addEventListener('blur', function (event) { sync(event.target, true); }, true);
  form.addEventListener('input', function (event) { sync(event.target, false); }, true);
  // A box and a file are done without leaving the field.
  form.addEventListener('change', function (event) { sync(event.target, true); }, true);
  // A failed submit: every field that fails, also one nobody touched. The focus goes to the
  // first, and its description is read with it.
  form.addEventListener('invalid', function (event) {
    announced.add(event.target);
    sync(event.target, false);
  }, true);

  // ---- once ----

  if (!button) return;
  form.addEventListener('submit', function () {
    // After the browser took the form: a button disabled before would not be sent along.
    window.setTimeout(function () { button.disabled = true; }, 0);
  });
  // Back to the page from the answer: it is the form as it was, and it may go again.
  window.addEventListener('pageshow', function () { button.disabled = false; });
})();
