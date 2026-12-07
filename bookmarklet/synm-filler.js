/*
 * SYNM filler: the shared form-filling code. Used two ways:
 *   - the bookmarklet (bookmarklet/install.html) loads this file from the GitHub Pages site and opens the panel;
 *   - the userscript (userscript/synm-filler.user.js) loads it with @require and opens the panel itself.
 *
 * Rules (brief D6): a person checks each item and clicks Submit; no stored passwords; no CAPTCHA solving;
 * file uploads stay manual. This code never submits, never logs in and never touches a file input.
 *
 * The Contribute form has not been mapped yet (it needs a logged-in account). Until it is:
 *   - choice fields (why money, who, phase, country, sector, activity, keywords) are filled by matching the
 *     option's visible label to SYNM's labels;
 *   - text fields are found by their label text (title, organiser, deadline, link...). Check them.
 *   - "Map this form" copies a description of every field (never values) so FIELD_MAP can be made exact.
 */
(function () {
  'use strict';
  if (window.SYNMFiller) { window.SYNMFiller.open(); return; }

  var me = document.currentScript && document.currentScript.src;
  var BASE = me ? me.replace(/[^/]*$/, '') : 'https://talws.github.io/SYNM/';
  var ITEMS_URL = BASE + 'items.json';
  var STORE = 'synm_filler_posted';

  // item field -> CSS selector on the Contribute form. null = find by label text (GUESS).
  var FIELD_MAP = {
    title: null, organizer: null, summary: null, url: null, apply_url: null, deadline: null, opens: null,
    location: null, amount_eur: null, amount_note: null
  };
  var GUESS = {
    title: /title|name of (the )?(call|opportunit)/i,
    organizer: /organi[sz]er|organi[sz]ation|provider|institution/i,
    summary: /description|summary|about/i,
    url: /website|more info|url|link/i,
    apply_url: /appl(y|ication).*(link|url)|how to apply/i,
    deadline: /deadline|closing|end date/i,
    opens: /open(ing)? date|start date/i,
    location: /location|city|venue/i,
    amount_eur: /amount|budget|financ/i,
    amount_note: /funding details|financial details|remuneration/i
  };
  // SYNM shows long labels for some of the short labels the pipeline uses
  var DISPLAY = {
    'Structural operations': 'To finance my structural operations', 'Project': 'To realise a project',
    'Research and development': 'To research and develop new ideas',
    'Bridging a funding gap': 'To bridge a period when I have to wait for money',
    'Long-term investment': 'To make a long-term investment', 'Mobility': 'For mobility purposes',
    'Skills development': 'To develop skills', 'Self-employed': 'A self-employed person',
    'For-profit': 'A for-profit organisation', 'Non-profit': 'A non-profit organisation',
    'Growing': 'A growing organisation', 'Established': 'An established organisation'
  };
  var MULTI = ['why_money', 'who', 'phase', 'country', 'sector', 'activity_type', 'keywords'];
  var TEXTLIKE = ['text', 'textarea', 'url', 'date', 'number', 'email', 'select-one', 'range'];

  function norm(s) { return (s || '').toLowerCase().replace(/[^a-z0-9]+/g, ''); }
  function posted() { try { return JSON.parse(localStorage.getItem(STORE) || '{}'); } catch (e) { return {}; } }
  function markPosted(id) { var p = posted(); p[id] = new Date().toISOString(); localStorage.setItem(STORE, JSON.stringify(p)); }

  function labelOf(el) {
    if (el.id) {
      var l = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
      if (l) return l.textContent.trim();
    }
    var p = el.closest('label');
    if (p) return p.textContent.trim();
    var g = el.closest('.form-group, .mb-3, div');
    var l2 = g && g.querySelector('label');
    return (l2 ? l2.textContent : el.placeholder || el.name || '').trim();
  }

  function usable(el) {
    return ['hidden', 'submit', 'button', 'password', 'file', 'image', 'reset'].indexOf(el.type) < 0 &&
      !el.closest('#synm-filler');
  }
  // Fields of the largest <form> on the page; if the page builds its form without a <form> element, all fields.
  function formFields() {
    var best = [];
    Array.prototype.forEach.call(document.forms, function (f) {
      var fs = Array.prototype.filter.call(f.querySelectorAll('input, textarea, select'), usable);
      if (fs.length > best.length) best = fs;
    });
    if (best.length >= 5) return best;
    return Array.prototype.filter.call(document.querySelectorAll('input, textarea, select'), usable);
  }

  function setValue(el, v) {
    var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype :
      el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    el.style.outline = '3px solid #f59e0b';
  }

  function fill(item) {
    var fields = formFields(), report = [];
    Object.keys(FIELD_MAP).forEach(function (key) {
      var v = item[key], sel = FIELD_MAP[key];
      if (v === null || v === undefined || v === '') return;
      var el = sel ? document.querySelector(sel) : fields.find(function (f) {
        return TEXTLIKE.indexOf(f.type) >= 0 && GUESS[key].test(labelOf(f)) && !f.value;
      });
      if (!el) { report.push('not found: ' + key); return; }
      if (el.type === 'date' && !/^\d{4}-\d{2}-\d{2}$/.test(v)) { report.push('check date: ' + key); return; }
      if (el.type === 'range' || el.type === 'number') v = Math.min(Number(v) || 0, Number(el.max) || 30000);
      setValue(el, String(v));
    });
    var boxes = fields.filter(function (f) { return f.type === 'checkbox' || f.type === 'radio'; });
    var selects = fields.filter(function (f) { return f.tagName === 'SELECT'; });
    MULTI.forEach(function (key) {
      String(item[key] || '').split(';').map(function (s) { return s.trim(); }).filter(Boolean).forEach(function (raw) {
        var want = [norm(raw), norm(DISPLAY[raw])];
        var box = boxes.find(function (b) { return want.indexOf(norm(labelOf(b))) >= 0; });
        if (box) { if (!box.checked) box.click(); (box.parentElement || box).style.outline = '3px solid #f59e0b'; return; }
        var s = selects.find(function (sel) { return Array.prototype.some.call(sel.options, function (o) { return want.indexOf(norm(o.textContent)) >= 0; }); });
        if (s) {
          var o = Array.prototype.find.call(s.options, function (o) { return want.indexOf(norm(o.textContent)) >= 0; });
          setValue(s, o.value); return;
        }
        report.push('no option for ' + key + ': ' + raw);
      });
    });
    return report;
  }

  function mapForm() {
    var desc = formFields().map(function (f) {
      return {
        tag: f.tagName.toLowerCase(), type: f.type, name: f.name, id: f.id, label: labelOf(f).slice(0, 80),
        required: f.required, options: f.tagName === 'SELECT' ? Array.prototype.map.call(f.options, function (o) { return o.textContent.trim(); }) : undefined
      };
    });
    var text = JSON.stringify({ page: location.pathname, fields: desc }, null, 1);
    var done = function () { alert('Copied a description of ' + desc.length + ' form fields (no values). Paste it into an email or an issue for whoever maintains the tool.'); };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () { prompt('Copy this text:', text); });
    else prompt('Copy this text:', text);
  }

  function el(tag, css, text) { var e = document.createElement(tag); if (css) e.style.cssText = css; if (text) e.textContent = text; return e; }
  function button(text, onclick) {
    var b = el('button', 'margin:2px 4px 2px 0;padding:3px 8px;border:1px solid #a8a29e;border-radius:4px;background:#fff;cursor:pointer;font:12px Arial,sans-serif;', text);
    b.type = 'button'; b.onclick = onclick; return b;
  }

  function panel(items) {
    var old = document.getElementById('synm-filler'); if (old) old.remove();
    var box = el('div', 'position:fixed;right:12px;bottom:12px;width:360px;max-height:65vh;overflow:auto;z-index:2147483647;' +
      'background:#fff;border:1px solid #d6d3d1;border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,.2);font:13px Arial,sans-serif;color:#1c1917;text-align:left;');
    box.id = 'synm-filler';
    var p = posted();
    var pending = items.filter(function (i) { return !p[i.id]; });
    var head = el('div', 'padding:8px 10px;background:#f5f5f4;display:flex;justify-content:space-between;align-items:center;position:sticky;top:0;');
    head.appendChild(el('b', '', 'SYNM items: ' + pending.length + ' to post'));
    var hb = el('span');
    hb.appendChild(button('Map this form', mapForm));
    hb.appendChild(button('Close', function () { box.remove(); }));
    head.appendChild(hb);
    box.appendChild(head);
    if (!formFields().length) {
      box.appendChild(el('div', 'padding:8px 10px;color:#b91c1c;', 'No form on this page. Open the Contribute page first, then click the bookmark again.'));
    }
    pending.forEach(function (it) {
      var row = el('div', 'padding:8px 10px;border-top:1px solid #e7e5e4;');
      row.appendChild(el('div', 'font-weight:bold;', it.title));
      row.appendChild(el('div', 'color:#57534e;', (it.status || '') + ' · deadline ' + (it.deadline || 'not found')));
      if (it.flags) row.appendChild(el('div', 'background:#fef3c7;padding:3px 6px;margin-top:3px;', 'Check: ' + it.flags));
      var msg = el('div', 'color:#b45309;margin-top:3px;');
      var bar = el('div', 'margin-top:4px;');
      bar.appendChild(button('Fill form', function () {
        var r = fill(it);
        msg.textContent = r.length ? 'Filled, with gaps: ' + r.join('; ') : 'Filled. Check every orange field, then Submit.';
      }));
      bar.appendChild(button('Mark as posted', function () { markPosted(it.id); row.remove(); }));
      var a = el('a', 'font-size:12px;', 'open source page'); a.href = it.url; a.target = '_blank'; a.rel = 'noopener';
      bar.appendChild(a);
      row.appendChild(bar); row.appendChild(msg);
      box.appendChild(row);
    });
    box.appendChild(el('div', 'padding:6px 10px;color:#78716c;font-size:11px;border-top:1px solid #e7e5e4;',
      'This never submits. Check every orange field, add any file yourself, then click Submit. "Mark as posted" is remembered in this browser only.'));
    document.body.appendChild(box);
  }

  function open() {
    fetch(ITEMS_URL + '?t=' + Date.now()).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(panel).catch(function (e) {
      var pasted = prompt('Could not load the list of items (' + e.message + ').\nPaste the contents of items.json here instead:');
      if (pasted) { try { panel(JSON.parse(pasted)); } catch (x) { alert('That was not valid items.json.'); } }
    });
  }

  window.SYNMFiller = { open: open, fill: fill, mapForm: mapForm };
  // The bookmarklet opens the panel at once; the userscript decides for itself (GM_info exists only there).
  if (typeof GM_info === 'undefined') open();
})();
