// ==UserScript==
// @name         SYNM filler
// @namespace    https://github.com/talws/SYNM
// @version      0.2.0
// @description  On the Creatives Unite Contribute page, lists the pipeline's items and fills the form from one of them. A person checks every field and clicks Submit.
// @match        https://creativesunite.eu/*
// @grant        none
// @require      https://talws.github.io/SYNM/synm-filler.js
// @updateURL    https://raw.githubusercontent.com/talws/SYNM/main/userscript/synm-filler.user.js
// @downloadURL  https://raw.githubusercontent.com/talws/SYNM/main/userscript/synm-filler.user.js
// ==/UserScript==

/*
 * The filling code lives in bookmarklet/synm-filler.js (published to GitHub Pages) and is shared with the
 * bookmarklet. This wrapper only adds a "SYNM filler" button (not on the login or register page) that opens
 * the panel. It never submits, logs in, or touches a file input.
 */
(function () {
  'use strict';
  if (/login|register/i.test(location.pathname)) return;
  // The Contribute page's address is not known yet, so instead of guessing, show a small button on every
  // creativesunite.eu page; clicking it opens the same panel as the bookmarklet.
  if (!window.SYNMFiller) return;
  var b = document.createElement('button');
  b.type = 'button';
  b.textContent = 'SYNM filler';
  b.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:2147483646;padding:6px 12px;border:0;border-radius:6px;' +
    'background:#b45309;color:#fff;font:bold 13px Arial,sans-serif;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.2);';
  b.onclick = function () { window.SYNMFiller.open(); };
  document.body.appendChild(b);
})();
