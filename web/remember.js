/*
 * remember.js - the submit page remembers the team name (the owner, 2026-11-19: "I don't want
 * to type it again and again").
 *
 * The name that was sent last is kept in this browser's local storage and put back into the
 * empty field the next time the page opens. It is a pseudonym the leaderboard shows anyway,
 * and it leaves the browser only as the form sends it. Where the storage is refused, the page
 * works as before.
 *
 * No text of its own, never innerHTML.
 */
'use strict';

(function () {
  var team = document.getElementById('team');
  if (!team || !team.form) return;
  var KEY = 'compete.team';
  var store;
  try {
    store = window.localStorage;
    if (!team.value) team.value = store.getItem(KEY) || '';
  } catch (refused) {
    return;
  }
  team.form.addEventListener('submit', function () {
    try { store.setItem(KEY, team.value); } catch (full) { /* then it is not kept */ }
  });
})();
