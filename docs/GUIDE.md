# How to use the SYNM opportunities tool

*A guide for people who don't write code.*

## What it does

Every morning the tool visits about 85 websites that publish opportunities for artists and cultural
organisations: open calls, residencies, grants, mentoring and training. It notes what is **new or changed**
since the day before and writes a short summary of each opportunity. It then:

- sends you an **email** with the list (and a spreadsheet attached);
- sends a short **notification to your phone**;
- puts the same list on **your own web page**.

You then post the ones you choose to the [SYNM index](https://creativesunite.eu/synm/) on Creatives Unite.
A **button in your browser** fills in SYNM's form for you. **You always check the details and press
Submit yourself**: the tool never posts anything on its own.

**Nothing runs on your computer.** The tool lives on GitHub (a free website for storing and running such
tools), and GitHub's own computers run it every morning. All you need is a web browser, an email account
and, if you like, a phone.

The guide has three parts:
- **Part 1** is the one-time setup (about 30-40 minutes, done once).
- **Part 2** is the daily routine (about 2 minutes per opportunity).
- **Part 3** covers problems and questions.

In this guide, **YOURNAME** stands for your GitHub user name. If your user name is `maria-arts`, your web page
is `https://maria-arts.github.io/SYNM/`.

---

## Part 1. One-time setup

You get **your own copy** of the tool on GitHub, with your own email, keys and web page. Nobody else's
accounts are involved, and you can't break the original.

### Step 1. Create a free GitHub account

1. Go to <https://github.com/signup> and follow the steps (email, password, user name).
2. Write down your **user name**: it becomes part of your web page's address.

### Step 2. Make your own copy of the tool

1. While signed in, open <https://github.com/talws/SYNM>.
2. Click the green **Use this template** button (near the top right), then **Create a new repository**.
3. Fill in the form:
   - **Owner**: you;
   - **Repository name**: `SYNM`;
   - choose **Public**. This keeps the daily runs and the web page free. Everything in it is public
     information about public calls, and your passwords are never stored there (see step 3).
4. Click **Create repository**. After a few seconds you are in your copy, at `https://github.com/YOURNAME/SYNM`.

From here on, every step happens **in your copy**.

### Step 3. Give the tool its "keys" (Secrets)

The tool needs a few keys and passwords to work. GitHub keeps them as **Secrets**: nobody can read them back,
not even you, and they never appear in the copy or on the web page.

To add one:
1. In your copy, click **Settings** (top menu; it may be under **…** on a small screen).
2. In the left menu, click **Secrets and variables**, then **Actions**.
3. Click the green **New repository secret** button.
4. Type the **Name** exactly as written below (capital letters, underscores), paste the **Secret**, then click
   **Add secret**. Repeat for each line.

| Name | What to paste | Where to get it |
|---|---|---|
| `DEEPSEEK_API_KEY` | The key for the AI that writes the summaries | Create an account at <https://platform.deepseek.com>. Go to **API keys**, then **Create new API key**, and copy it. Add a few euros of credit under **Top up**: one day costs about 1-2 cents. |
| `SMTP_HOST` | `smtp.gmail.com` | (the email is sent from a Gmail account) |
| `SMTP_PORT` | `465` | |
| `SMTP_USER` | The Gmail address that will send the daily email | Best: create a new Gmail account just for this tool. |
| `SMTP_PASSWORD` | A Gmail **app password** (16 letters), **not** the normal Gmail password | Sign in to that Gmail account and turn on **2-Step Verification** (Google Account, then **Security**). Then open <https://myaccount.google.com/apppasswords>, type the name "SYNM", click **Create**, and copy the 16 letters. |
| `MAIL_TO` | Who receives the daily email | Your own address, or several separated by commas. |
| `NTFY_TOPIC` | A made-up name for your phone notifications | Invent something long and hard to guess, such as `synm-k7q2x9w4`. Anyone who knows it can read the notifications. |

The email and phone lines are optional: without them the tool still runs and updates the web page.

### Step 4. Switch on your web page

1. In your copy: **Settings**, then **Pages** (left menu).
2. Under **Build and deployment**, set **Source** to **GitHub Actions**. It saves by itself.

### Step 5. Get the notifications on your phone (optional)

1. Install the free **ntfy** app ([Android](https://play.google.com/store/apps/details?id=io.heckel.ntfy) or
   [iPhone](https://apps.apple.com/app/ntfy/id1625396347)).
2. Tap **+** (subscribe to topic) and type exactly the name you chose for `NTFY_TOPIC`.

Each morning's summary arrives there. If something goes wrong, you get an alert marked "failed".

### Step 6. Run it for the first time

1. In your copy, click **Actions** (top menu).
   - If you see a green button such as **I understand my workflows, go ahead and enable them**, click it.
2. On the left, click **Daily SYNM run**.
3. On the right, click **Run workflow**, then the green **Run workflow** button in the small box.
4. Wait. The first run reads every website and takes about 15-40 minutes; refresh the page now and then.
   - A **green tick** means it worked: the email arrives, and your web page is at
     `https://YOURNAME.github.io/SYNM/`.
   - A **red cross** means it failed (see Part 3).

After that it runs **by itself every morning at about 07:00 (CET)**, and once a week it re-checks which websites
still answer. You don't have to do anything. Each run handles up to 120 web pages, so the first few days fill
the list up gradually; after that, only new and changed opportunities are read.

### Step 7. Install the "SYNM filler" button (each person who posts)

1. In the browser you use for Creatives Unite, open `https://YOURNAME.github.io/SYNM/install.html`.
2. Follow the three steps on that page: show the bookmarks bar, then drag the orange button onto it.

The button needs **no extension, no installation and no administrator rights**, so it also works on most work
computers. Several people can use it; each one installs the button in their own browser.

### Step 8 (once, recommended). Help the button learn the form

The tool has not seen SYNM's Contribute form yet, because that needs a login. So the button guesses where the
title, deadline and links go. To make it exact:
1. Log in to Creatives Unite and open the Contribute page.
2. Click **SYNM filler**, then **Map this form** at the top of the box. This copies a list of the form's fields
   (their names only, nothing you typed).
3. Paste that into an email to whoever maintains the tool.

---

## Part 2. Every day: from the notification to SYNM

### 1. Read the notification or the email

The phone notification says something like: *"SYNM digest 2026-12-05: 4 new or changed. 4 new or changed,
2 expiring soon, 31 open in total."* Tap it to open your web page.

The email has the same list. At the top are the opportunities that are **NEW** (yellow label) or **CHANGED**
(blue label), then all the others still open, sorted by deadline. Each one shows:

- the **status**:
  - *Available*;
  - *Expiring soon* (deadline within 14 days);
  - *Expected* (not open yet);
  - *Check date* (no deadline found);
- the title, organiser, place and a 1-2 sentence summary;
- the SYNM categories already chosen for you (sector, type of activity, who can apply, and so on);
- the money: the amount in euros if stated, and a note with the details;
- a yellow **Check:** box when something needs your judgement. For example:
  - the dates on the page don't agree;
  - the call is outside SYNM's countries (such as the UK, the US or Japan);
  - the amount is above SYNM's €30,000 slider;
  - the page could not be read and the details came from elsewhere.

Decide which ones to post. Summaries are written by a computer, so **always open the opportunity's own
page** (click its title) and check the key facts: deadline, who can apply, amount.

### 2. Post an opportunity with the "SYNM filler" button

1. Log in to [creativesunite.eu](https://creativesunite.eu/login.php) as usual.
2. Open the **Contribute** page, the form for adding an opportunity.
3. Click **SYNM filler** on your bookmarks bar. A box opens in the bottom-right corner with the
   opportunities waiting to be posted.
4. On the one you want, click **Fill form**. Every field it filled gets an **orange outline**.
5. Go through the form from top to bottom:
   - check every orange field and correct anything that is wrong;
   - fill in any field left empty (the box tells you which ones it couldn't fill);
   - add an image or file yourself if the form asks for one.
6. Click the website's own **Submit** button.
7. Back in the box, click **Mark as posted**. That opportunity won't show again in this browser.

Don't want to post one? You can just ignore it, or click **Mark as posted** to hide it.

**No button?** You can always post by hand: copy each detail from the email into the form.

---

## Part 3. Problems and questions

**I got no email this morning.**
Open your copy on GitHub and click **Actions**.
- A **red cross** on today's run means it failed: click it to see where. You should also have had a phone alert.
- A **green tick** means the run worked and the email settings need checking (Part 1, step 3). The most common
  cause is the normal Gmail password used instead of an app password.

**The phone alert says "SYNM run failed".**
Usually the AI key ran out of credit, or GitHub had a hiccup.
1. Check your DeepSeek balance.
2. Run it again: **Actions**, then **Daily SYNM run**, then **Run workflow**.

**The button says "Could not load the list of items".**
Your web page isn't published yet (Part 1, steps 4 and 6), or there is no internet connection. The box then asks
you to paste the list instead: open `https://YOURNAME.github.io/SYNM/items.json`, select everything, copy, and
paste it in.

**The button says "No form on this page".**
You are not on the Contribute page. Log in, open Contribute, and click the button again.

**The button filled something wrong.**
Correct it by hand before you press Submit. The filling is only a starting point. If the same field is always
wrong, use **Map this form** (Part 1, step 8).

**An opportunity is outside Europe. Should I post it?**
That's your call. The tool keeps such calls but marks them with a Check note. Some are open to European artists
(a residency in Japan, for example). Others are only for people from one region.

**Some websites are listed as "could not be read".**
Some sites block automated visitors. The tool respects that and does not force its way in. The bottom of each
email lists them, and the file **sources/unresponsive.md** in your copy explains each one. Check those sites by
hand now and then, or subscribe to their newsletters.

**How do I add or remove a website?**
1. In your copy, open the folder **sources**, then the file **candidates.csv**.
2. Click the pencil icon (**Edit this file**).
3. Add a line in the same format as the others (name, web address, and `listing` for a page that lists many
   calls or `single_call` for one call). Or delete a line.
4. Click **Commit changes**, then **Commit changes** again.

The weekly check, every Monday, picks it up. To apply it at once, go to **Actions**, then **Check sources**, then
**Run workflow**.

**How do I stop it?**
In your copy: **Actions**, then **Daily SYNM run**, then the **…** button (top right), then **Disable workflow**.
Do the same for **Check sources**. Enable them again the same way.

**Will my copy get improvements made to the original?**
Not by itself: your copy is independent. When the maintainer announces an improvement, they can tell you which
files to replace, or you can make a fresh copy and add the secrets again (about 10 minutes).

**What does it cost?**
- GitHub: nothing (public copy).
- Email and phone notifications: nothing.
- The AI summaries: about 1-2 cents a day with DeepSeek (the first days cost a little more).

**Is anything private on the web page?**
No. It shows only public information about public calls. Your keys and passwords stay in GitHub Secrets and are
never shown. Remember that **anyone can see your copy and your web page**.
