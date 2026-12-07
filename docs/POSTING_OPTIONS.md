# Getting items onto SYNM

SYNM has **no API, feed or import**. Items go in only through the Contribute form, which needs a
logged-in account. These rules apply to every option below:

- a person checks each item and clicks Submit;
- no stored passwords;
- no CAPTCHA solving;
- file uploads stay manual;
- creativesunite.eu's terms are respected.

## Recommended order

1. **Now: the bookmarklet (option 2) or the userscript (option 1).** Both are built and share one filling
   script (`bookmarklet/synm-filler.js`, published to GitHub Pages), so both update themselves. The bookmarklet
   needs no extension and no admin rights; install it from https://talws.github.io/SYNM/install.html.
2. **In parallel: ask Creative FLIP (option 8).** A bulk/CSV upload or contributor access would remove
   the manual step entirely. A draft request is below.
3. **For a backlog: the Playwright script (option 4)**, if a batch of 20+ items ever needs posting in one sitting.

## The options

| # | Option | How it works | Cost | Pros | Cons |
|---|---|---|---|---|---|
| 1 | **Userscript** (Tampermonkey, Violentmonkey, Greasemonkey): `userscript/synm-filler.user.js` | A panel on the Contribute page lists pending items from the published `items.json`; "Fill form" fills it | Free | Auto-updates via `@updateURL`; works in the user's own logged-in browser; nothing to install beyond the extension | Chrome may need "Allow user scripts" switched on (Extensions > Tampermonkey > Details); text-field matching is a guess until the form is mapped |
| 2 | **Bookmarklet** (built): `bookmarklet/install.html` | A bookmark that loads the shared filling script from GitHub Pages; same panel as the userscript; falls back to pasted JSON | Free, no extension, no admin rights | Works on managed/work browsers that block extensions; auto-updates (it loads the current script each time) | One click per visit; stops working if creativesunite.eu ever adds a Content-Security-Policy that blocks outside scripts (then use pasted JSON or option 4) |
| 3 | Small browser extension (Chrome MV3 / Firefox) | Same as the userscript, packaged | Free (store listing optional) | More robust; no user-script toggle | More work to maintain and to publish |
| 4 | Playwright or Selenium, visible browser | Script opens the form, the user logs in themselves in that window, the script fills, then pauses for the human to Submit | Free; Python/Node on the user's machine | Good for batches | Setup per machine; breaks if the form changes |
| 5 | Claude in Chrome, or Cowork's built-in browser | Claude fills the form from the review sheet and stops before Submit | Paid Claude plan | No code | Slower; paid plan |
| 6 | Generic autofill extensions | Saved profiles per item | Free | No code | Manual setup per item; poor for many items |
| 7 | Fully manual from the HTML digest | Copy-paste | Free | Always works | Slowest |
| 8 | **Ask Creative FLIP** for bulk/CSV upload or contributor access | Email the site operators | Free | Could remove the manual step | Depends on them |

## Installing the userscript

1. Install Tampermonkey (Chrome, Edge, Firefox) or Violentmonkey.
2. Open `https://raw.githubusercontent.com/talws/SYNM/main/userscript/synm-filler.user.js`
   and accept the install.
3. In Chrome: Extensions > Tampermonkey > Details > switch on **Allow user scripts**.
4. Log in to creativesunite.eu yourself and open the Contribute page. The panel appears bottom-right.
5. For each item: **Fill form**, check every highlighted field, add any file by hand, click Submit, then
   **Mark posted** (kept in your browser only).

**Mapping the form (once):** on the Contribute page, click **Map this form**. It copies a description of
every field (name, label, type, options; never values) to the clipboard. Paste it into an issue on this
repository; the field map in the userscript is then filled in so text fields match exactly.

## Draft request to Creative FLIP (option 8)

> Subject: Bulk contribution to SYNM
>
> Hello, we collect open calls for artists and cultural organisations (residencies, grants, mobility,
> training) from about 80 European sources and check each one by hand before posting it to SYNM through
> the Contribute form. We post about N items a week. Would you consider a CSV/JSON upload, or a
> contributor account with batch submission? Our records already use SYNM's filter labels
> (why you need money, who you are, phase, country, sector, type of activity, keywords, amount).
> A sample is at https://talws.github.io/SYNM/items.json. Thank you.

Fill in N and the sender before sending; nothing is sent automatically.
