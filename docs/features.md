# Using each feature

One section per feature: what it does, what it needs, how to turn it on, how to check it worked and how to
turn it off. Set Curator up first ([Before you start](before-you-start.md), then your install guide) and
read [Going live](going-live.md) for the preview switches.

- [Changing a setting](#changing-a-setting)
- [Your own labels](#your-own-labels)
- [The Review page](#the-review-page)
- [Your family's rules](#your-familys-rules)
- [Parent tips](#parent-tips)
- [Age groups](#age-groups)
- [Match check](#match-check)
- [Logo check](#logo-check)
- [Most Watched collections](#most-watched-collections)
- [The leak sweep](#the-leak-sweep)
- [The weekly email](#the-weekly-email)
- [Running a command](#running-a-command)
- [Updates](#updates)

## Changing a setting

Settings live in one of two places.

**On the Settings page.** If you used the setup page, everything it asked is changed there: open Curator's
page and open **Settings** in the ☰ menu at the top right. Click **Change** beside an answer, change it, save. Curator restarts by
itself. What the page saved wins over the same setting anywhere else, so change those here and nowhere
else.

**Going live** (`MODE` and `MOVES`) is on the **Tools** page if you used the setup page; see
[Going live](going-live.md). Otherwise they are named settings like the ones below.

**As a named setting.** A few things are not on the page: the weekly email (`SMTP_...`,
`REPORT_TO`), `PAGE_URL`, `PAGE_HOSTS`, `CA_FILE` and the Claude model. (The daily update check is switched
on the **Updates** page; `UPDATE_CHECK` sets it for good.) (`SWEEP_MINUTES` and `WATCH_DAYS`
are on Plex's **Advanced** step of Settings; as named settings they count only without the setup page.)
A named setting the setup page also asks about is ignored once the page has saved its answer. Where you put
one depends on your install:

- **Docker Desktop, Linux, or a NAS (a Compose file):** add a line under `environment:` in `compose.yaml`,
  lined up with `TZ`, in the form `NAME: value`. Then apply it with `docker compose up -d` (on a NAS, save
  and redeploy the project or stack).

  ```yaml
      environment:
        TZ: Europe/London
        PAGE_URL: "http://192.0.2.10:8080"
  ```

  Put each value in double quotes, and write a `$` in it as `$$` (Compose reads a single `$` as the start
  of a variable).

  On Linux you can keep them in a `.env` file beside `compose.yaml` instead, one `NAME=value` per line;
  `.env.example` lists them all. That is the better place for passwords (`chmod 600 .env`).
- **Unraid:** on the **Docker** tab click Curator's icon and choose **Edit**. At the bottom click **Add
  another Path, Port, Variable, Label or Device**, set **Config Type** to **Variable**, put the setting's
  name in **Key** and its value in **Value**, then **Add** and **Apply**.

The README has the [full list of settings](../README.md#settings).

## Your own labels

**What it does.** You overrule Curator on any title by labelling it yourself. Your label always wins:
Curator moves the title to match and keeps it there, puts your label back when a move makes a new item on
the server, and with Claude or your own model your labelled titles become examples of your taste.

**Your sorting is kept.** Curator never takes a title out of a Kids library by itself unless it has an adult
rating (PG-13, R, TV-MA and so on), whether you put it there or Curator did. If it thinks one isn't for kids,
the title stays and waits on [the Review page](#the-review-page) under **Flagged in Kids**, with **Keep in Kids** (your `kids`
label) and **Take out** (your `not-kids` label). Until you
choose, a child's account that can see the Kids library still sees it. Curator takes its parent tip off, and
with [age groups](age-groups.md) its own age label too, so an account limited to age labels doesn't see it.

| Server | For kids | Not for kids |
|---|---|---|
| Plex (a label) | `kids` | `not-kids` |
| Jellyfin, Emby (a tag) | `curator-kids` | `curator-not-kids` |

**How to label a title on Curator's page.** Type part of its name in **Find a title** at the top of any
page and press Enter. Each title has **For kids** and **Not for kids**, and **Clear my label** once
it has yours. **Library** in the menu at the top lists every title you labelled. Only titles Curator
has judged are listed, so in preview with Claude or a model the list stays empty until you go live (with
Simple it fills in preview too).

**How to label a title on the server.** The menu names can differ a little between versions.

- **Plex:** open the title, click the pencil (**Edit**), choose **Sharing**, type the label in **Labels**
  and save.
- **Jellyfin:** open the title, the `...` menu, **Edit metadata**, scroll to **Tags**, add the tag and save.
- **Emby:** open the title, the `...` menu, **Edit Metadata**, add the tag under **Tags** and save.

**What happens next.** Curator sees the label at its next nightly run and moves the title to the right
library (when `MOVES` is live). To have it happen now, [run it once](#running-a-command).

**To undo.** Remove your label, or press **Clear my label** on the Find page. Curator's own call (`ai-kids`
or `ai-not-kids`) counts again, except that a title in a Kids library that Curator thinks isn't for kids stays
there and waits for you on the Review page.

`LABEL_KIDS` and `LABEL_NOT_KIDS` change the names. Don't edit the `ai-` labels: Curator writes those
itself and overwrites them.

## The Review page

**What it does.** It is the one place Curator asks for your time, and it shows how little: under the title,
how many titles wait out of how many the last run looked at (*7 titles need you. The rest of 508 are
sorted.*), and below that how many are for kids, how many are not, and what the run moved or would move.

Two kinds of title wait on the page:

- **Flagged in Kids:** a title in a Kids library that Curator judged not for kids.
  It stays where it is until you press **Keep in Kids** or **Take out**.
- **Undecided:** Claude (or the model, or the rules) couldn't call a title. It has **For kids** and
  **Not for kids**. The outlined button is the guess. An unsure title sits where the guess says while it
  waits, so one guessed for kids may already be in a Kids library: the card says **In** and the library.

Each card has what you need to answer: the poster, the rating, the genres, Curator's guess, the reason, and the parent
tip if there is one. With [age groups](#age-groups) on, a kids guess also says which group it would go in.
A title judged before version 1.7 shows its rating and genres after the next nightly run.

**Wrong matches**, with Radarr or Sonarr, lists the folders your server matched to another title, each with
**Fix** and **Leave as is**; see [Match check](#match-check). They don't count as titles that need you.

**Sorted automatically this week** unfolds at the bottom of the list: the titles it was sure of in
the last 7 days (the newest 50), each with its call and its reason. Read it when you want to check Curator's
work. Disagree with one? Click its name, then label it yourself.

**Find a title** at the top finds any other title to label it yourself; see
[Your own labels](#your-own-labels).

**Open it.** `http://localhost:8080` on the machine that runs Curator, or `http://<that machine's
address>:8080` from another device if your install publishes the port (the Unraid and NAS guides do). It
asks for a login (user `curator` and your page password) or, with no password set, for a page code from
Curator's log. [Troubleshooting](troubleshooting.md#curators-page-asks-for-a-code) says where to find it.

**Use it.** Press a button. The title gets your label on the server at once, exactly as if you had added it
by hand, and is moved straight away when `MOVES` is live. This works in preview too: a button press is your
decision, not Curator's.

Not sure about a title? Its name is a link to its page on TMDb (themoviedb.org), which opens in a new tab.
A title has the link once a nightly run has seen its TMDb id on your server; one without an id stays plain
text.

**To undo.** Your last 15 answers are listed under **Recent decisions**, each with an **Undo** button.
Undo takes your label off and puts the title back where Curator's own guess says, except that a title in a
Kids library is never taken out by Undo: it waits on the page again.

**A long list.** With `JUDGE=rules` and `RULES_MIDDLE=ask`, every in-between title waits here until you
choose, so the first list is long. Go through it for the titles you want in Kids and press **For kids** on
those. Then, when five or more unsure titles are left that are guessed not for kids, press **Leave all out
of Kids** above the list and confirm:

- It covers only unsure titles guessed not for kids that the last run saw in a main library. A kids guess, a
  title in a Kids library, and the titles flagged in Kids still get an answer each.
- Nothing moves and nothing is written to your server: those titles are already outside Kids. Curator stops
  asking about them. They are not your labels, so they don't appear on the **Library** page.
- A title comes back to the page if it is judged again, because its rating or genres changed, or if it
  turns up in a Kids library.
- **Ask me about them again**, below the list, brings them all back. To put just one in Kids, find it by
  name at the top.

<img src="images/decide-simple.png" width="560" alt="The Review page with the Simple rules: 10 of 508 titles are waiting, and above the eight the rules weren't sure of is the button Leave all 8 out of Kids">

Changing the in-between choice, or the kids ratings and genres, also works on the titles already waiting:
the rules go through them again at the next run.

## Family rules

**What it does.** The **Family rules** page holds, in plain sentences, what counts as a kids title in your
house. The text becomes part of the question put to Claude or your model with every title. It starts from
a built-in rule: a kids title is one made for children, or for the whole family to watch together.

<img src="images/rules.png" width="560" alt="The Family rules page: the rules in a text box with ready-made lines under it, Test a title and Re-check older answers beside it, and the titles the rules judged against their rating">

**Needs.** Claude or a model; a free AI service is enough. With Simple (`JUDGE=rules`) the page shows the
ratings and genres that decide instead, and says how to switch.

<img src="images/rules-simple.png" width="560" alt="The Family rules page with the Simple rules: the kids ratings, the kids genres and what happens to the titles in between, then what rules in your own words would add">

**Write them.**

1. Open **Family rules** in the menu.
2. Change the text: say what is in, what is out, and name a few titles you count each way. The buttons
   under the box add a ready-made line (older films, scary villains, a death in the story, anime and more),
   which you then change to fit.
3. Press **Save rules**. The rules are used from the next run on; nothing restarts.

The rules can be 4,000 characters long, because they are sent with every title. Also tell Curator how old
the children are: **Children** on the **Who decides** step of the Settings page, or `AUDIENCE` (for example
`ages 3 and 6`).

**Test a title.** Once Curator is live, type a title or part of its name in **Test a title** beside the box
and press **Test**. Claude or your model judges that one title by your saved rules, and the page shows the answer
with its reason, beside the answer the title had before. This is the title's answer from then on: it is
labelled, and moved if moves are on. A test costs one call. In preview nothing is sent, so there is no test
yet.

**Re-check older answers.** New rules apply to titles judged from then on. The page counts the titles that
were judged before your rules last changed, and **Re-check N titles** has them looked at again in the next
runs:

- The count and what it costs are shown before you press. With a free model it costs nothing.
- It takes at most half of the nightly limit (`MAX_CALLS_PER_RUN`) and leaves the last tenth of the monthly
  budget alone, so new titles are always judged first. A big library takes a few nights.
- Titles you labelled yourself are skipped: your label stands whatever the rules say.
- A title in a Kids library that the new rules judge not for kids stays there and waits for you on the
  Review page.
- **Changed by new rules** lists every title whose answer changed. **Stop** ends it; titles already
  judged again keep their new answer. Pressing the button after a later change starts the list afresh.

**Where your rules beat the rating.** Two tabs, with the reason for each title: the ones with a kids rating that
were kept out, and the ones without a kids rating that were let in. A Kids folder filled by rating, or a
rating limit on the server, gets these wrong. The kids ratings are the ones in `RULES_KIDS_RATINGS`.
Titles you labelled yourself aren't listed: where those are is your decision, not the rules'.

**Check it worked.** After **Save rules** the log says `family rules page: rules saved`, and at the start it says
`family rules: from the Family rules page`. If it says `built-in default`, no rules of your own are in use.
With Simple there is no such line, because rules in words aren't used.

**A rules file instead.** For a Curator managed from files: put a text file at `/config/policy.txt` (the
`config` folder beside `compose.yaml`; on Unraid `/mnt/user/appdata/curator/config`), or name another path
with `POLICY_FILE`. [`policy.example.txt`](../policy.example.txt) is a start. Curator reads the file at every
run, so an edit needs no restart. Rules saved on the page win over the file; **Go back to the file** under
the box undoes that. If a rules file is there but can't be read, Curator stops and says why.

## Parent tips

**What it does.** A Kids folder says only yes or no. A parent tip says what to expect: for a kids title with
a scary or sad moment, Claude or your model writes one or two short sentences on what the title is like and
the part to know about, for example:

> A bright animated pirate adventure with songs and slapstick sword fights. A loud, dark storm at sea comes about an hour in, so a little one may want you close for that part.

Gentle titles get no tip. A tip comes in the same answer as the title's decision, so it adds almost
nothing to the cost.

**The Parent tips page.** **Parent tips** in the menu lists every kids title with a tip, newest first, to
read before movie night. On each one:

- **Change tip** opens a box with the tip in it. Write your own (up to 400 characters; line breaks are joined
  into one line) and press **Save tip**.
- **No tip for this one** drops it, for a title your children already know well.
- **Back to Claude's tip** (or the model's) undoes your change. On a title it wrote no tip for, the button
  is **Remove my tip**.

Your tip, or your choice of none, stays when the title is judged again or moved. The box at the top finds any
kids title, with or without a tip, so you can write one for a title that had none. The Review page and the
weekly email show the same tip.

<img src="images/tips.png" width="520" alt="The Parent tips page: kids titles with their tips, one of them written by the family, each with Change tip and No tip for this one">

**In the summaries (optional).** Ticked, Curator also puts the tip at the top of the title's summary on
the server, starting with `Parent tip:`, where the family sees it in the player. For a show, the tip is also
put on each episode, because some players only show episode descriptions.

**Needs.** Claude or a model of your own (not `JUDGE=rules`, which goes by the rating and can't say what
happens in a title), and `MODE` on live: in preview nothing is sent to the model, so no tip is written yet.

**Turn on the summaries.** Tick **Write parent tips into the summaries** on the **Options** step of the
Settings page, or set `PARENT_NOTES=1`. The Parent tips page works either way.

**Check it worked.** After the next run the log has lines like `parent tip set: Title`. Open that title on
your server and read its summary. A change on the Parent tips page goes into the summary at the next nightly
run.

**Turn it off.** Untick the box (or `PARENT_NOTES=0`). Curator stops writing and changing tips in the
summaries. Tips already written stay there; to remove one, edit the summary on the server and delete its
first line. While the summaries are on, don't delete a tip on the server: the next run writes it back. Use
**No tip for this one** on the Parent tips page instead. Curator takes its tip off by itself when a title
leaves the kids library.

Good to know: Curator locks the summary of a title it wrote a tip on, so a metadata refresh keeps the tip.

## Age groups

A different set of kids titles for each child. It has its own guide: [Age groups](age-groups.md).

## Match check

**What it does.** Sometimes the media server matches a folder to the wrong movie or show. Curator compares
each title with what Radarr and Sonarr have for the same folder and re-matches the ones that differ. On
Plex, titles it merged into one by mistake are split first.

**Why it matters, even with Kids folders of your own.** The server takes a title's poster, summary and rating
from its match, not from the folder. A kids film matched to a grown-up film of the same name shows that
film's poster and summary on the kids' home screen, and a rating limit on a child's account goes by that
film's rating. Curator also judges a title by its match, so a wrong match means it judged another film; it
runs this check first for that reason. A folder of your own doesn't catch any of this.

**Needs.** Radarr for movies, Sonarr for shows. It does not need Claude, and it works with your folders as
they are, also while the rest of Curator stays on preview.

**See it.** The wrong matches are on the [Review page](#the-review-page) under **Wrong matches**, each with
the poster and rating the server shows now:

- **Fix** re-matches that one title now, also on preview. It runs like a Tools button, so the Tools page
  shows how it went.
- **Leave as is** is for when Radarr or Sonarr is the one that's wrong. The nightly check then leaves that
  title alone, until either side changes its match. **Matches left as they are**, folded below the list,
  has **Check it again** for each.

<img src="images/matches.png" width="560" alt="The Review page's Wrong matches: a kids film Plex shows as a 1986 film rated R, and a show Plex hasn't matched, each with Fix and Leave as is; one match left as it is, folded below">

**Turn it on.** **Wrong matches** on the **Advanced** step of the Settings page, or `MATCH_FIX`: `preview`
lists the wrong matches (log and Review page), `live` also fixes them each night, `off` skips the check. It
does not wait for `MODE`.

**Check it worked.** The log has one line per wrong match, starting `match:`, and a total: `match check: 3
wrong, 3 fixed`. On preview each line ends in `preview`. The list is also kept in `matches.json` in the
data folder; what the Review page shows is in `matches_open.json`, and the ones you left as they are in
`matches_left.json`. To run only this check now, use `--matches` ([Running a command](#running-a-command)).

**Limits.** At most 10 fixes a night (`MAX_MATCH_FIXES_PER_RUN`); a **Fix** on the page doesn't count
towards it. The weekly email lists each match still wrong once, and how many were fixed that week. The
Tools page's **Match check** says how many were fixed this week too.

## Logo check

**What it does.** The title logo is the artwork some players show in place of the title's name. The
metadata sometimes carries another film's logo, or one in another language. Curator shows each logo to
Claude once, and swaps a wrong one for another of the server's logos for that title.

**Needs.** Claude (`JUDGE=claude`) and `MODE` on live, also for the **Check logos** button and `--logos`.
With a model of your own or rules only it is skipped, and the log says so.

**Turn it on.** **Wrong title logos** on the **Advanced** step of the Settings page, or `LOGO_CHECK`:
`preview`, `live` or `off`.

**Cost.** Looking at a logo is one Claude call, with `LOGO_CHECK` on preview as well as on live, because
Curator has to look to know whether the logo is wrong. Claude is shown the logo picture, the title's name
and its original title, for grown-up titles as well as kids ones. It comes out of the same monthly budget, after the kids decisions. Each
logo is looked at once, and again only if the server changes it. Set `LOGO_CHECK=off` if you don't want to
spend on it.

**Check it worked.** The log has one line per wrong logo, starting `logo:`, and a total: `logo check: 40
checked, 2 wrong, 2 fixed`. On preview each line ends in `preview`. The list is also kept in
`logo_fixes.json` in the data folder. To run only this check now, use `--logos`.

**Limits.** At most 20 replacements a night (`MAX_LOGO_FIXES_PER_RUN`).

## Most Watched collections

**What it does.** Four collections that Curator keeps up to date every night: **Kids Most Watched Movies**
and **Kids Most Watched TV** in the kids libraries, **Most Watched Movies** and **Most Watched TV** in the
main ones. Titles are ranked by the number of different days they were watched in the last 90 days, so six
plays in one afternoon count once. A movie needs plays on at least 2 different days to count, a show on 3.
The lists hold up to 20 movies and 15 shows.

**Needs.** Plex, Tautulli, and `MODE` on live. Not available on Jellyfin or Emby.

**Turn it on.** Give Tautulli's address and API key on the **Options** step of the Settings page (or
`TAUTULLI_URL` and `TAUTULLI_KEY`). The key is in Tautulli under **Settings**, **Web Interface**.

**Check it worked.** After the next run the log has a line per collection, such as `Kids Most Watched
Movies: 20 titles` (on preview: `would hold 20`). In Plex, open a library and choose **Collections**.

**Change it.** **Days of watch history for Most Watched** on the **Advanced** step of Settings (or
`WATCH_DAYS` without the setup page) sets how many days of history count.

**Turn it off.** Empty the Tautulli address. The collections stay as they were; delete them in Plex if you
don't want them. While it is on, Curator deletes one of its collections only when it has become empty.

## The leak sweep

**What it does.** Plex only. On Plex the kids folder sits inside the main folder, and now and then Plex adds
a kids title to the main library as well, so it shows twice. Every 30 minutes Curator looks for that and,
when it finds one, asks Plex to scan the main library again, which drops the duplicate. It deletes no file.

**Needs.** The `.plexignore` files from the README's [Folder layout](../README.md#plex). The sweep repairs
leaks; the ignore files are what keeps the libraries apart.

**It is on by default** and runs in preview too. **Minutes between leak sweeps** on the **Advanced** step
of Settings (or `SWEEP_MINUTES` without the setup page) changes how often; `0` turns it off.

**Check it worked.** When it finds something the log says `leak sweep: Movies has kids files from ...`. To
run it now, use `--sweep`.

## The weekly email

**What it does.** One short email a week: how many titles wait for your decision (with a link to the decide
page), how many were judged and moved, what was fixed, and the month's Claude spend. With Claude or a model,
**New in Kids this week** lists the titles moved into a Kids library that week (the newest 10), each with
its [parent tip](#parent-tips).

**Needs.** An email account that can send through SMTP, and `MODE` on live. No weekly email is sent in
preview.

**Turn it on.** These are named settings ([Changing a setting](#changing-a-setting)), not on the Settings
page:

| Setting | What to put |
|---|---|
| `SMTP_HOST` | your email provider's SMTP server, for example `smtp.example.com` |
| `SMTP_PORT` | `587` (Curator uses STARTTLS; port 465, which wants SSL from the first byte, doesn't work) |
| `SMTP_USER` | the account's login, usually its email address |
| `SMTP_PASS` | its password. Many providers (Gmail among them) want an app password here, not your normal one |
| `REPORT_TO` | where the email goes |
| `SMTP_FROM` | optional: the sender shown, if it differs from `SMTP_USER` |
| `PAGE_URL` | optional: the Review page's address as you open it, for the link in the email |

All of the first five except the port are needed; with one missing, no email is sent. The day is **Weekly
email on** on the **Advanced** step of the Settings page, shown there once these settings are in and Curator
has restarted (or `REPORT_WEEKDAY`, Monday = 0, Sunday = 6). The email goes out after that day's nightly run.

**Check it worked.** Send one now: press **Send a test email** on the Tools page (the button is there once
the email settings are), or run:

```
docker compose exec curator python curator.py --report --test
```

It answers `weekly report sent`, or `weekly report skipped: SMTP settings not set` when one of the settings
is missing, or the error your email provider gave. If it says sent and nothing arrives, look in the spam
folder.

**Turn it off.** Remove `SMTP_HOST`.

## Running a command

Several sections above say "run it now". The easy way is the **Tools** page: open Curator's page, open
**Tools** in the ☰ menu at the top right and press the button. One job runs at a time, and the page shows the log while
it runs.

<img src="images/tools.png" width="560" alt="The Tools page: a button for each command, and the recent log">

| Button | The same as |
|---|---|
| **Run now** | `--once` |
| **Try one title** | `--only "Title"` |
| **Check matches** | `--matches` |
| **Check logos** | `--logos` |
| **Sweep for leaks** | `--sweep` |
| **Send a test email** | `--report --test` |
| **Restart** | restarting the container |

A button shows only when your Curator can do the job: the logo check needs Claude, the sweep needs Plex, the
test email needs the email settings. Taking the age labels off again and updating Curator are not on the
page; those stay commands.

To type a command instead, where you type it depends on your install:

- **Docker Desktop and Linux:** in a terminal in the folder that holds `compose.yaml`:
  `docker compose exec curator python curator.py --once`
- **Unraid:** on the **Docker** tab click Curator's icon, choose **Console**, and type
  `python curator.py --once`
- **NAS or Portainer:** open a terminal (**Console** or **Exec**) on the `curator` container in the
  container app and type `python curator.py --once`
- **Anywhere, from a terminal on the Docker machine:** `docker exec curator python curator.py --once`

| In place of `--once` | What it does |
|---|---|
| `--once` | the whole nightly run, now |
| `--only "Title"` | judges one title again (the exact title), as **Test** on the Family rules page does. With `MODE` on live it also writes that title's parent tip, even when parent tips are off |
| `--matches` | the match check only |
| `--logos` | the logo check only |
| `--sweep` | the leak sweep only (Plex) |
| `--report --test` | sends the weekly email now, marked as a test |
| `--remove-age-labels` | takes Curator's age labels off again |

`--once`, `--only` and `--matches` follow your switches: on preview they list, on live they change.
`--logos` does nothing until `MODE` is live, then follows `LOGO_CHECK`. The sweep, the test email and
removing age labels act at once.

The output of these commands prints in the terminal you typed them in. It is not in
`docker compose logs` or on the Tools page.

## Updates

Curator tells you when a new version is out. Once a day it asks GitHub for its list of releases; nothing
about your setup or your library is sent. When there is a newer version:

- a banner at the top of each page says so, with a link to the **Updates** page (not on
  Settings, where **Dismiss** would lose what you typed). **Dismiss** hides it for a week; a version newer still
  brings it back at once.
- the **Updates** page (open **Updates** in the ☰ menu at the top right) shows each newer version's release notes and the steps to
  update for each kind of install.

<img src="images/updates.png" width="560" alt="The Updates page: a newer version is available, with its release notes, a Check now button and the steps to update for Docker Compose, Unraid and a NAS">

**Check now** on the Updates page asks GitHub straight away. **Stop checking by itself** turns the daily
check off (only Check now asks then), and the same button turns it back on. `UPDATE_CHECK=off` as a named
setting ([Changing a setting](#changing-a-setting)) turns it off for good, and the page can't switch it on.
The Updates page's choices are saved in the data folder (`update.json`).

Curator doesn't install updates itself. To replace its own image it would need the Docker socket, and
anything holding that controls the whole computer, so the page shows the one command or click that does it
instead: the same steps as your install guide's **Updating** section. Settings and decisions are kept.

**To check it worked:** the Updates page says "Last checked: just now" after **Check now**, and "This is the
newest version" or "Version ... is available". If it says it couldn't reach GitHub, see
[Troubleshooting](troubleshooting.md#the-updates-page-says-it-couldnt-reach-github).
