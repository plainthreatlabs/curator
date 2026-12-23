# Changelog

What changed in each version of Curator. The release page on GitHub is made from the section for its tag
(`.github/workflows/release.yml`), so a new version gets its section here before the tag is pushed.

## 1.12.1

A security update. Upgrading is recommended; nothing needs to be done by hand, and your settings are kept.

**Security**
- Pillow, the library Curator opens pictures with, moves from 11.3.0 to 13.0.0. The old version has known security
  holes, some of them critical, that a specially made picture could use. Curator opens title logos from your media
  server and from the picture sites it lists when the logo check is on, so a bad picture could have reached it.
  One hole of medium severity, in a part Curator doesn't use, has no fix yet.

Nothing else changed.

## 1.12.0

The match check shows what it found on the Review page, with a button to fix each wrong match. Upgrading is
recommended if you use Radarr or Sonarr; nothing needs to be done by hand, and your settings are kept.

**Added**
- **Wrong matches** on the Review page: each folder your media server matched to another title than Radarr or
  Sonarr have, with the poster and rating the server shows now and why it matters. Until now these were only
  in the log.
- **Fix** re-matches one title now, also while the match check is on preview. It runs like a Tools button:
  the Tools page shows how it went, and during a nightly run it asks you to try again later. Radarr or Sonarr is asked
  again first, so a folder given another id since the check is not matched to the old one.
- **Leave as is**, for when Radarr or Sonarr is the one that's wrong: the nightly check leaves that title
  alone until either side changes its match. **Matches left as they are**, folded below, has **Check it
  again** for each.
- The Tools page's **Match check** says how many were fixed this week.

**Changed**
- The weekly email lists each match that is still wrong once, with a link to the Review page. Before, on
  preview, one wrong match could be listed up to seven times as one Curator "could not fix", and the email
  said "Fixed 0" when nothing had been tried.
- The match check reads each title's rating and poster with its match (no extra call on Plex or Jellyfin;
  Emby is asked for the rating in the same request).

**Tests**
- Unit tests for the page's list staying one list however many nights run, Leave as is skipped by the live
  check and back when an id changes, Check it again, Fix reading Radarr or Sonarr again, a fix that doesn't
  take, a title that is gone, a title name with HTML in it, the buttons without a login, from another site,
  with a bad key or while a run is going, the match check switched off, and the weekly email listing each
  match once. The demo shows the new list.

**Docs**
- The match check guide says why a wrong match matters with Kids folders of your own, and how to use the
  new buttons; the README's "Already have a Kids library?" table has a row for it. New picture of the list.

## 1.11.0

A new look for every page: a dark theme with title posters, a menu bar along the top, and much less text.
Upgrading is optional; nothing needs to be done by hand, and your settings, labels and rules are kept.

**Added**
- **Posters** on every title card (Review, Library, Parent tips, Family rules and Age groups). Curator
  fetches each one through your media server, at most four at a time and with a short timeout, and keeps a
  small copy in its data folder; your browser never gets the server's key, and a poster request that the
  server redirects elsewhere is not followed. A title without a poster shows its rating instead. A full nightly
  run clears out the posters of titles that are gone.
- **A menu bar** at the top of every page, with the count of titles waiting on **Review**, **Find a title**
  on the right, and the pages used less often (Tools, Settings, Updates) under the ☰ button.
- Two open-licence fonts, Figtree and Source Serif 4 (SIL Open Font Licence, in `fonts/`), served by Curator
  itself, so the pages fetch nothing from elsewhere.

**Changed**
- Pages have shorter names: **Review** (was To decide), **Library** (Labelled titles), **Family rules**
  (Your rules), **Tools** and **Settings**. The two kinds of waiting title are **Flagged in Kids** and
  **Undecided**.
- The Review page leads with the count and three figures (for kids, not for kids, moved), a preview banner
  with **Go live**, and jump links to each list. Recent decisions are compact, each with **Undo**.
- The Family rules page puts the rules box beside **Test a title** and **Re-check older answers**, and the
  titles where the rules beat the rating sit under tabs. The Age groups page uses tabs too.
- Explanations are shorter on every page; a parent tip folds away under its card.
- The weekly email names the Review page: the subject says "to review" and the button **Review now**.
- The log says `family rules page:` where it said `your rules page:`.

**Tests**
- Unit tests for the poster route (fetched once behind the login and kept, a bad name refused, a failed fetch
  showing a plain picture without retrying for a day, unused posters cleared), the Plex, Jellyfin and Emby
  poster addresses (only poster addresses fetched, a non-image or oversized answer refused), a run keeping
  and dropping a title's poster address, two requests for one poster at once, a poster asked for after a
  restart, a redirect not followed with the key, the figures staying beside the title under the update notice,
  and the page fonts served without a login.

## 1.10.0

The Age groups page now says what to do on each child's account and shows where a rating gets a title's age
wrong. Upgrading is optional; nothing needs to be done by hand.

**Added**
- **Each child's account**, at the top of the Age groups page: one line per group with the labels (on
  Jellyfin and Emby, tags) to allow a child of that age, including any age label of yours between two groups,
  and how many titles that gives them. While age labels are on preview it says to wait until they are live.
- **Where Curator and the rating disagree**, on the same page: the kids titles Claude or your model put in an
  older or a younger group than their rating would, each with the reason and its parent tip. US ratings only;
  not shown with the Simple rules, where the age is the rating.

**Changed**
- The Age groups box on the setup and Settings pages says who it is for: children far apart in age.

**Fixed**
- A title deleted from the server stayed on the Age groups page and in its counts. It leaves them after the
  next nightly run that sees every library. A group you chose for it is kept, and goes back on the title if
  it returns.

**Tests**
- Unit tests for the account lines (a label of yours between groups, the counts), the titles against their
  rating (unrated, your own label and the Simple rules left out), and a deleted title leaving the page, coming
  back with your choice or with Curator's label still known as Curator's, and a run that missed a library
  marking nothing. The demo has three age groups and shows both lists.

**Docs**
- The age groups guide starts with who needs it, and answers why not a library per child or the server's
  rating limit. The README's comparison row says the same, and shows the Age groups page.

## 1.9.0

Parent tips are on a page of their own now: read every kids title's tip before movie night, change one that's
wrong and drop one you don't need. Upgrading is optional; nothing needs to be done by hand.

**Added**
- **Parent tips**, a new page in the menu. With Claude or a model it lists every kids title with a tip, newest
  first, and finds any kids title by name. **Change tip** keeps your own words, **No tip for this one** drops it,
  and **Back to Claude's tip** undoes that. Your choice stays when a title is judged again or moved, and is
  kept in `tips.json` in the data folder.
- The page works with tips kept out of the summaries too: the tips were written all along, and the page says
  how to put them in the summaries. With the Simple rules it says what tips need.
- The weekly email lists **New in Kids this week**: the titles moved into a Kids library that week (the newest
  10), each with its tip.
- The setup and Settings pages show an example tip beside **Write parent tips into the summaries**.

**Changed**
- The decide page, its list of what Curator sorted this week, the weekly email and the summaries all show the
  same tip: yours if you changed it, else the one written for your own kids pick, else the judge's.
- A tip is always one line of plain text, at most 400 characters. With the Simple rules no tip is
  written, not even one saved on the page while a model was deciding. A tip with a blank line in it would have
  left its second half in the title's own summary.

**Fixed**
- The guide said a tip deleted from a summary on the server stays gone. While tips are in the summaries, the
  next run writes it back; **No tip for this one** is the way to drop one now.

**Security**
- The page's buttons need the page login, refuse a form sent from another site and never act on a GET, like
  the other pages. A tip you type is cleaned to one line, shown escaped, and written only into that title's
  summary (and a show's episodes).

**Tests**
- Unit tests for the page (login, another site, a bad request, an overlong tip, save, none, back), which tip a
  title gets, a nightly run writing your tip once and taking it off again, preview writing none, and the
  email's list. The demo has the page and the email list, with made-up titles.

**Docs**
- The README's comparison with a hand-sorted Kids folder has a row for parent tips; the feature guide and the
  setup page guide describe the page.

## 1.8.0

Your family's rules are written on a page now, tried on one title, and applied to the titles already judged
with one button. Upgrading is recommended with Claude or a model: **Try one title** did not judge a title
again. Nothing needs to be done by hand, and a `policy.txt` file keeps working.

**Added**
- **Your rules**, a new page in the menu. With Claude or a model it holds the family's rules in a text box,
  starting from the built-in ones. **Save** takes effect at the next run: no file, no `config` folder and
  no restart. The rules can be 4,000 characters long.
- **Ready-made lines** under the box (older films, scary villains, a death in the story, anime, superheroes
  and more): one press adds the line, and you change it to fit.
- **Try them on one title.** Type part of a title's name; the page shows the new answer and its reason
  beside the answer the title had. On live this is the title's answer from then on.
- **Judge them again with these rules.** The page counts the titles judged before your rules last changed
  and what judging them again costs. Only when you press the button are they looked at again, at up to half
  the nightly limit and never into the last tenth of the monthly budget, so new titles go first. Titles you
  labelled are skipped, a title in Kids that the new rules doubt stays there and waits for you, and
  **Changed by your new rules** lists every answer that changed. **Stop** ends it.
- **What your rules caught**: the titles with a kids rating that were kept out, and the ones without a kids
  rating that were let in, each with its reason.
- With the Simple rules the page shows the ratings and genres that decide, and what rules in your own words
  would add.

**Changed**
- The rules are read at every run. A rules file (`policy.txt`) edited by hand no longer needs a restart
  either.
- Rules saved on the page win over a rules file. **Go back to the file** (or to the built-in rules) undoes
  that, and keeps what you wrote in `policy.before-reset.txt` in the data folder.
- A change to the rules or to the children's ages no longer needs `decisions.json` deleted to reach the
  titles already judged: the button above does it, and keeps your answers.
- Titles you left out of Kids in one go stay left out when they are judged again and the answer is still
  not for kids.
- The log's line at the start reads `family rules: from the Your rules page`, `from /config/policy.txt` or
  `built-in default`.

**Fixed**
- **Try one title** on the Tools page and `--only "Title"` did nothing for a title Curator had already
  judged: the old answer was kept and no model was asked. They judge the title again now, which costs one
  call with Claude.

**Security**
- The new page's buttons need the page login and refuse a form sent from another site, like the other
  pages. The rules are your own text; they are shown escaped and sent only to the model you chose.

**Tests**
- Unit tests for the page (login, another site, an empty and an overlong save, a file that can't be read),
  the try, judging again within its share of the night and the budget, and the two lists. The demo has the
  page, with made-up titles.

**Docs**
- The README, the feature guide and the four install guides describe the page; new installs have no rules
  file to copy. The `config` folder stays in the example Compose file and the Unraid template for files of
  your own, such as a certificate. The roadmap item "What Curator found" keeps only the weekly email count.

## 1.7.0

The decide page shows how little it asks of you, gives each title's rating and genres, and settles a long
list with one button. Upgrading is optional; nothing needs to be done by hand.

**Added**
- **The count.** The line under the page's title reads *7 of 508 titles are waiting for your decision*, and
  the page says what the last run found: how many titles it looked at, how many are for kids, how many it
  moved (or would move, in preview), how many a model has not judged yet, and how many can't be moved
  because they aren't in Radarr or Sonarr. The numbers appear after the first nightly run on this version.
- **Leave all out of Kids.** With five or more unsure titles guessed not for kids, one button answers them
  together, after a confirm step. It covers only titles the last run saw in a main library, so nothing moves
  and nothing is written to your media server; Curator stops asking about them. One comes back if it is
  judged again or turns up in a Kids library, and **Ask me about them again** brings them all back. This is
  for the long first list the Simple rules make.
- **What Curator sorted by itself this week**, folded away under the list: the titles it was sure of in the
  last 7 days with the reason for each. A title's name opens **Labelled titles** to overrule it.
- The demo shows the Simple rules with `-e JUDGE=rules`.

**Changed**
- Each waiting title shows its rating and genres, and the library it is in now: an unsure title guessed for
  kids may already be in a Kids library while it waits. Titles judged before this version show them after
  the next nightly run.
- The button that agrees with Curator's guess is outlined on unsure titles. With age groups on, a kids guess
  says which group it would go in.
- With the Simple rules, a change to the in-between choice, the kids ratings or the kids genres now reaches
  the titles the rules already decided, at the next run. Before, it only applied to titles judged afterwards,
  so the titles already waiting stayed on the page.
- The demo runs as live with moves on preview, which is what its judged titles always showed.

**Fixed**
- With the Simple rules the page said "The rules wasn't sure"; it says "weren't" now.

**Docs**
- The README, the feature guide and the going-live guide describe the count, the long list and the week's
  list; the roadmap item "What Curator found" keeps only its weekly email half. The pictures are retaken.

## 1.6.1

The list of titles you labelled is in the menu now. Upgrading is optional; nothing needs to be done by hand.

**Changed**
- **Labelled titles** sits in the menu at the top of every page, next to **To decide**. It opens the page
  that lists the titles you labelled and finds any other title to label it; the link at the bottom of the
  decide page is gone. The page is called Labelled titles now, and its count of your labels is under the
  title.

**Docs**
- The README and the feature guide point to **Labelled titles** in the menu; the pictures are retaken.

## 1.6.0

Curator no longer takes titles out of a Kids library on its own, and you can label any title from its page.
Upgrading is recommended; nothing needs to be done by hand.

**Changed**
- A title in a Kids library that Curator thinks isn't for kids is no longer moved out at night. It stays where
  it is and waits on the decide page under **In your Kids library, Curator has doubts**, with **Keep in Kids**
  and **Take out**. Titles with an adult rating (PG-13, R, TV-MA and so on) still move out by themselves. The
  log lists the titles that wait. Undo on the decide page no longer moves a title out of a Kids library
  either: it waits on the page again.
- **Find any title** at the top of the decide page opens a new **Find a title** page: search any title Curator
  has judged and press **For kids** or **Not for kids**, without opening the media server's edit menus. With
  nothing typed it lists every title you labelled, each with **Clear my label**.
- The `curator_pending_decisions` metric, the count on the decide page and the weekly email include the
  titles that wait in a Kids library, so the count can jump after the first night on 1.6.0 (most of all with
  moves still on preview, where nothing was moved out before).
- The **Ask me** choice for in-between titles no longer says they are kept out of kids: one already in a Kids
  library stays there while it waits.

**Fixed**
- In preview, a label of yours on a title that had been moved was forgotten the night after. It is now kept
  until Curator is live and can put it back on the moved title.

**Tests**
- New tests for titles that wait in a Kids library, Undo, the Find page (login, escaping, a long search) and
  the label kept in preview.

**Docs**
- The README's "Already have a Kids library?" and "Your own labels", the feature guide, Going live and
  Troubleshooting describe the above. New picture of the Find page; the decide page, email and Tools pictures
  are retaken.

## 1.5.2

A clearer message for a common Plex address mistake. Upgrading is optional; nothing needs to be done by hand.

**Changed**
- When Plex is given with `https://` and an IP address, the setup page now says why that fails (Plex's own
  certificate only fits its `plex.direct` name) and to use `http://` on the home network instead. Before, it
  talked about certificate files that don't apply to Plex.

**Docs**
- Troubleshooting covers the Plex case under "Curator doesn't trust its certificate".

## 1.5.1

A smoother Plex sign-in. Upgrading is optional; nothing needs to be done by hand.

**Changed**
- **Sign in with Plex instead** now opens Plex's sign-in page in a new tab by itself. Before, it showed a
  link you had to find and press. Sign in there, then come back to the setup tab and press **Test and
  continue**. If plex.tv can't be reached, the new tab says so. The setup page still uses no JavaScript.

**Docs**
- The setup guide and the screenshot of the first step describe the new tab.

## 1.5.0

An easier setup. Upgrading is optional; nothing needs to be done by hand, and a Curator that is already set up
works as before.

**Added**
- **Sign in with Plex** on the setup page's first step, so you don't have to dig the token out of Plex Web.
  Press **Sign in with Plex instead**, sign in on Plex's own page in a new tab, then press **Test and
  continue** with the token box empty. Curator never sees your password, and the sign-in shows in Plex under
  **Authorized Devices** as Curator, where you can remove it. Only this button makes the setup page talk to
  plex.tv; typing a token works as before.

**Changed**
- The Folders step asks Radarr or Sonarr whether they can see each kids folder, so a typo shows on the page
  and not at the first live run, when titles would move to a folder no library reads. Make the folder first
  (it can be empty).
- Without a page password, the browser you save the setup in stays signed in through the restart that
  follows, instead of asking for a new code from the log straight away. Another browser, or a later restart,
  still asks for the code.
- The setup page asks what a newcomer would otherwise miss: the time zone has to be chosen when the container
  is on UTC (so the nightly run doesn't land in the evening), the libraries step lists how to make a missing
  kids library, the gateway boxes fold away behind a tick box, and the weekly email day shows only once email
  is set up.

**Docs**
- The Docker Desktop guide downloads the Compose file with one command, so nobody ends up with
  `compose.yaml.txt`. The NAS guide warns about QNAP's own use of port 8080 on the line itself.
- The setup guide, Before you start and the README describe the Plex sign-in, the folder check and staying
  signed in, and the README says when Curator talks to plex.tv. The setup screenshots show the new steps.

## 1.4.0

A new look for Curator's pages. Upgrading is optional; nothing needs to be done by hand, and nothing about how
Curator works has changed.

**Changed**
- Each page opens with a dark panel holding the title, the row of links and, on **Tools**, the mode, the last
  run and how many titles wait for you, shown as small status lights. A light that needs you (preview mode, or a
  run that went wrong) blinks a few times when the page opens, then stays lit; it doesn't blink on a device set to
  reduce motion, or while the page reloads itself during a run.
- The rest of the page is a cool grey with white panels, and headings use a condensed label face. The fonts are
  ones your device already has, so nothing is downloaded.
- The weekly email keeps its plain layout, in the new colours.

**Tests**
- The menu and figures that open a page move into the top panel and nothing else does, a mail's figures stay a
  plain strip, the fonts fit inside a style attribute, and a page that reloads itself doesn't blink.

**Docs**
- The screenshots in the README and the guides show the new look.

## 1.3.0

Claude can be reached through a gateway of your own, and a free service or a model of your own can have
Claude as its stand-in. Upgrading is optional; nothing
needs to be done by hand.

**Added**
- **A Claude address of your own** (`CLAUDE_URL`, `CLAUDE_URL_KEY`, on the setup page under Claude). For a
  gateway that speaks the Anthropic API: every Claude call, the logo check included, goes there first and to
  the Anthropic API when it fails (after three failures in a row, straight to the API for the rest of the
  run). Calls through either count against the monthly budget.
- **Claude when the model doesn't answer** (`LLM_FALLBACK=claude`, a tick box under the model on the setup
  page). A title the model misses (it is down, busy, over its own limit, or its answer can't be read) goes to
  Claude through the Anthropic API instead of waiting for the next night. It needs an API key and stays within
  the monthly budget; once that is spent, the model carries on alone. After three misses in a row Claude answers
  for the rest of the run, so a model that is off costs no waiting. Each decision records which one made it.

## 1.2.0

Curator now tells you when a new version is out. Upgrading is optional; nothing needs to be done by hand.

**Changed**
- Once a day Curator asks GitHub for its list of releases. When a newer version is out, a banner on the page
  says so; **Dismiss** hides it for a week, and a version newer still brings it back at once.
- An **Updates** page, in the row of links at the top: your version, when it last checked, a **Check now**
  button, the release notes of every newer version, and the steps to update for Docker Compose, Unraid and
  NAS container apps. Curator doesn't install updates itself: that would need the Docker socket, which
  controls the whole computer.
- Nothing about your setup or your library is sent: the check is a plain request for the release list. Turn it off on the
  Updates page, or for good with `UPDATE_CHECK=off`. The page's choices are kept in the data folder
  (`update.json`).

**Tests**
- The update check is tested without reaching GitHub: release notes are escaped, a dismissed banner comes
  back after a week or for a newer version, a failed check says why and tries again sooner, a second click
  while GitHub is slow doesn't ask again, a damaged `update.json` breaks no page, and the page and its buttons
  need the login.
- The release refuses a tag that isn't the version in `curator.py`, and a test keeps that version the same as the
  newest section here.

**Docs**
- The features guide has an Updates section, Troubleshooting covers a check that can't reach GitHub, and each
  install guide's Updating section points to the Updates page.

## 1.1.2

The setup and Settings pages now show only the settings that do something in your setup. Upgrading is optional; nothing needs to be done by hand, and nothing you saved before is removed.

**Changed**
- With the Simple rules, the pages no longer offer parent tips, a TMDb key, the logo check or the limit on titles sent to Claude, none of which the rules use. The Simple rules also no longer look up TMDb keywords they don't read.
- With your own model, the logo check and its limit are hidden (the logo check needs Claude). The page wording says "your model" instead of "Claude".
- Without Radarr or Sonarr, the match check and the limits on moves and match fixes are hidden; they need one of them to do anything.
- Tautulli, the leak sweep and the watch days stay Plex-only, as before.
- A setting that is hidden is no longer saved when you skip a step, and a value sent for a hidden field is ignored.
- On Plex, the start note asking you to set the match and logo checks to live now shows only for a setup made in `.env`, not for one made on the setup page.

**Tests**
- A new test tries every server, every choice of who decides, with and without Radarr/Sonarr, and fails if a setting shows where it does nothing. A new setting can't be added without saying where it works.

**Docs**
- The setup page guide says which settings show for which setup.

## 1.1.1

A security and safety update. Upgrading is recommended; nothing needs to be done by hand.

**Security**
- After you enter the setup or page code, the browser now keeps a long random token instead of the code itself, so the cookie can't be used to guess the code faster than the slowed-down code form allows.
- Wrong page logins wait 2 seconds and are checked one at a time. A flood of logins is answered with "busy, try again" (503) instead of being checked.
- A page password saved on the setup page is kept only as a salted hash. One saved by an earlier version is converted when Curator starts.
- A page password set in the environment that is shorter than 10 characters is warned about in the log.

**Changed**
- The match check (`MATCH_FIX`) and the logo check (`LOGO_CHECK`) now start on preview on Plex too, as they already did on Jellyfin and Emby. If you installed without the setup page and want them to keep fixing things, set both to `live`. Curator says so in its log at start.
- An empty Most Watched list removes only a collection Curator made, never one of yours with the same name.

**Docs**
- The README says up front that Curator starts in preview, runs free with the Simple rules, and stops Claude at a monthly budget. It also says where it has been tested.
- New pictures for the Who decides step and the Settings page.

## 1.1.0

Tidier pages

- Every page has one row of links under its title: To decide, Age groups, Tools, Settings. The setup steps are links too.
- The summary step has a Change link beside each answer.
- The page password is now at least 10 characters and typed twice. It stays optional; without one, the page asks for a code from the log.
- A refused click shows its reason in the title's card instead of a pop-up, and the cursor moves on to the next title.
- Preview notes are grey and errors red; the code page says where to find the log.
- Plainer wording throughout, and new pictures in the guides.

Upgrade: pull the new image and restart. Settings and decisions are kept.

## 1.0.0

The first release. Curator keeps a separate Kids library on Plex, Jellyfin or Emby: each night it decides which movies and shows suit your children, moves them into or out of the Kids folders through Radarr and Sonarr, and leaves the uncertain ones for you on a small web page.

- Claude decides, following rules you write in plain language. It also runs with a model on your own machine, or with no model at all.
- A setup page walks you through the first start; no settings file to edit.
- Optional: parent tips for kids titles with a scary or sad moment, Most Watched collections from Tautulli, age groups, and a weekly summary email.

Try it first without installing anything: the demo in the README ("Look before you install") shows every page with made-up titles.

Install: Docker Desktop (Windows or Mac), Linux, a NAS (Synology, QNAP) or Unraid. Start with the README.

Image: `ghcr.io/plainthreatlabs/curator:1.0.0` (also `:1.0` and `:latest`), for Intel/AMD and 64-bit ARM.
