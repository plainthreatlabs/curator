<img src="logo.svg" width="88" alt="Curator logo">

# Curator

Curator keeps a separate Kids library on your media server: Plex, Jellyfin or Emby. Each night it decides
which movies and shows suit your children, moves them into (or out of) the Kids folders, and leaves the
uncertain ones for you to settle on a small web page. You choose who makes the calls: free rules on ratings
and genres (what the setup page starts with), a model on your own machine or a free AI service, or Claude,
following rules you write in plain language; see [Who decides](#who-decides).

It starts in preview: it lists what it would do and changes nothing on your server until you switch it to
live. With Claude it stops at a monthly budget you set (US$1 unless you change it).

<img src="docs/images/decide.png" width="520" alt="Curator's Review page: 7 titles need you, the rest of 508 are sorted. Two flagged in the Kids library, each with its poster, rating, genres, the reason, Keep in Kids and Take out, then five undecided ones, each with For kids and Not for kids, and two wrong matches with Fix and Leave as is">

It is a small Python program in one container. It is not affiliated with Plex, Jellyfin, Emby, Anthropic,
Radarr, Sonarr or Tautulli.

## Already have a Kids library?

Good: Curator works with it, not instead of it. A Kids Movies and a Kids TV library that only your children's
accounts can see is where Curator starts. What it adds is keeping those two libraries right without you
sorting each title.

| | A Kids folder you fill by hand | With Curator |
|---|---|---|
| How many titles need you | Every one | Only the ones Curator isn't sure of. Its page counts them against what it looked at (7 of 508 in the picture above), and gives each one's rating, genres and the reason, so an answer takes seconds, on a phone too |
| The titles you already sorted | Stay where you put them | Stay where you put them: Curator never takes a title out of a Kids library by itself, unless it has an adult rating (PG-13, R, TV-MA and so on). One it flags waits on the Review page with **Keep in Kids** and **Take out** |
| Changing your mind about one title | Move its files, or change its tag, by hand | Find it on Curator's page and press **For kids** or **Not for kids**: it is moved, and stays your choice even after a move or a new file |
| A title someone else adds or requests | Usually lands in the main folder (the default root folder in Radarr, Sonarr and request apps) until you move it | Sorted overnight once Curator is live, and moved through Radarr/Sonarr so their records stay right |
| The library you already have | Sorted one title at a time | Gone through in the first nights after you switch Curator to live; preview lists what it would do first |
| An old film rated G that frightens a four-year-old, or a film with no rating at all | The rating decides, here and in the servers' own parental limits: let in, or blocked | With Claude or a model of your own, judged on what happens in it; the ones it isn't sure of wait for you on a small page |
| Knowing what's in a title before you press play | Nothing: a folder only says yes or no | With Claude or a model, a short [parent tip](docs/features.md#parent-tips) for each kids title with a scary or sad moment, such as *"A bright animated pirate adventure with songs and slapstick sword fights. A loud, dark storm at sea comes about an hour in, so a little one may want you close for that part."* All of them are on one page to read before movie night, where you can change one or drop it, and they can go at the top of each title's summary |
| Rules of your own (nothing with a pet dying, anime only when it is made for children) | In your head, one title at a time; whoever else adds a title has to know them | Written once on the [Family rules](#family-rules) page in plain sentences. Every new title is judged by them, you can try them on one title, and the page lists what they caught that the rating missed |
| Children of different ages | A library per age, with a folder to pick for every new title, or tags added by hand for the youngest, which gets harder as the library grows | [Age groups](#age-groups): each child's account gets its own list from the one Kids library, labelled by Curator. Nothing moves, and a title in the wrong group is one choice on its page (Plex needs Plex Pass; with the Simple rules the age comes from the rating) |
| A folder your server matched to the wrong film | Found when someone notices: the kids' home screen shows the other film's poster and summary, and a rating limit goes by its rating | The [match check](docs/features.md#match-check) compares each folder with Radarr/Sonarr and lists the wrong ones on the Review page, with **Fix** on each; on live it fixes them each night. It needs no AI and works with your folders as they are |
| Plex putting kids titles back in the main library | Found when someone notices | The leak sweep takes them out again (Plex only) |

The free Simple rules go by the rating and the genre, like the servers' own limits, and send the titles in
between to you. Judging what happens in a title takes Claude (within a monthly cap you set, US$1 to start)
or a model of your own; see [Who decides](#who-decides).

**You may not need it** if you add every title yourself, pick the Kids folder in Radarr or Sonarr as you go,
and your children are close in age. That works, and Curator adds little. The match check is the part still
worth having then: it catches a wrong match in the folders you already keep, with the rest of Curator left
on preview.

## Look before you install

The demo shows every page with made-up titles. It asks for no login, contacts nothing and keeps nothing:

```sh
docker run --rm -p 127.0.0.1:8080:8080 ghcr.io/plainthreatlabs/curator python demo.py
```

Open <http://localhost:8080> for the Review page, `/find` (Library) to find a title and label it, `/rules` for
the family rules and what they caught, `/tips` for the parent tips, `/setup` for the setup page, `/ages` for age groups,
`/settings` and `/email`.
The pictures in these guides come from it. The demo has no login, so it listens on this computer only.

The demo shows Claude deciding. To see the free Simple rules, where more titles wait and one button settles
the lot, add `-e JUDGE=rules` before the image's name.

## Which server does what

| | Plex | Jellyfin | Emby |
|---|---|---|---|
| Kids / not-kids decisions, your own labels, the Review page | yes | yes | yes |
| Moves through Radarr/Sonarr | yes | yes | yes |
| Parent tips in the summary | yes | yes | yes |
| Age groups: a different set of titles for each child (optional) | yes, with Plex Pass | yes | yes |
| Match check, logo check | yes | yes | yes |
| Leak sweep | yes | not needed | not needed |
| Most Watched collections (needs Tautulli) | yes | no | no |

Plex support is the oldest and has had the most use. Jellyfin and Emby support is newer: it has been tested
against real servers, but run it in preview for a while before going live. On Jellyfin and Emby, labels are
tags (see "Your own labels" below). The match check and the logo check start on preview there. The leak
sweep repairs a fault only Plex has, so the other two don't need it.

## What it does

Every night, in this order (step 5 is Plex only):

1. **Fixes wrong matches.** A title your server matched to a different movie or show than Radarr/Sonarr
   have for that folder is re-matched (on preview, listed on the Review page with a **Fix** button). On Plex, titles it merged by mistake are split first.
2. **Decides kids or not-kids** for each new or changed title. Titles with an adult rating (PG-13, R, TV-MA
   and so on) are not-kids without asking. Everything else goes to Claude once; the answer is kept and only
   asked again if the title's facts change.
3. **Moves titles** between the main folder and the Kids folder by asking Radarr/Sonarr, so their records
   stay right. A title already in a Kids folder is only taken out by itself when it has an adult rating; any
   other it judges not for kids stays there and waits for you on the Review page.
4. **Writes parent tips** (with Claude or a model): for a kids title with a scary or sad moment, a short
   note on what the title is like and the part to know about. They are all on the **Parent tips** page,
   where you can change one or drop it; switched on, each one also goes at the top of the title's summary.
5. **Builds Most Watched collections** from Tautulli's history (optional).
6. **Checks title logos** and replaces one that names a different title.

Between runs, on Plex, it watches for kids titles that leaked back into the main library and has Plex drop
them. On one day a week it emails a short summary (optional). When a new version of Curator is out, its page
shows a banner and an **Updates** page with the release notes and the steps to update; Curator doesn't
update itself ([Updates](docs/features.md#updates)).

## Age groups

For children far apart in age; with one child, or children close in age, one Kids library is enough. Why
not a library per child, or the server's rating limit: [Do you need it?](docs/age-groups.md#do-you-need-it)

Optional, and off until you set it. Give Curator your age groups (`AGE_GROUPS=4,7,10`) and it labels each
kids title with the youngest group it suits: `age-4`, `age-7` or `age-10`. You then let each child's account
on the server see only the labels up to their age, so a four-year-old and a ten-year-old get different
lists from the same kids library. The age comes from what happens in the title, not from its rating. It
starts in preview, your own age label on a title always wins, and one command removes the labels again.
Its page says which labels to allow each child, and lists the titles where a rating limit would get it wrong.

<img src="docs/images/ages.png" width="520" alt="The Age groups page: for each child's account the labels to allow and how many titles they give, then an old G film Curator put from age 10 and the titles it put younger than their rating, each with the reason">

The guide, with the steps for each server: [docs/age-groups.md](docs/age-groups.md).
What is planned next is in [ROADMAP.md](ROADMAP.md).

## Your own labels

**Your own labels always win.** Mark a title for kids or not for kids and Curator follows it from then on:

- **It moves the title to match**, and never moves it back.
- **It keeps your choice through moves.** A move can make a new item on the server, without its labels;
  Curator puts yours back on it.
- **It learns from it.** With Claude or a model, your labelled titles are sent as examples of your taste, so
  it leans the same way on a sequel or a title like it.
- **It leaves your sorting alone.** Curator never takes a title out of a Kids library by itself unless it has
  an adult rating. One it flags waits for you instead, with **Keep in Kids** and **Take out**.

Label a title either way:

- **On Curator's page:** type part of its name in **Find a title** at the top and press **For kids** or **Not for
  kids**. **Library** in the menu lists the titles you labelled, each with **Clear my
  label** (a label put on in the server shows there after the next nightly run). The page lists the titles Curator has judged,
  so in preview with Claude or a model it stays empty until you go live.
- **On the server:** Plex: the labels `kids` and `not-kids`. Jellyfin and Emby: the tags `curator-kids` and
  `curator-not-kids`. The prefix is there because these servers fill a title's tags with keywords from
  TMDb, and `kids` is one of them. `LABEL_KIDS` and `LABEL_NOT_KIDS` change the names. Where to click on
  each server is in [Using each feature](docs/features.md#your-own-labels).

<img src="docs/images/find.png" width="520" alt="The Library page: every title labelled by hand, with its poster, with your label, Curator's call, and buttons to change or clear it">

Curator's own calls show as `ai-kids` / `ai-not-kids`. On Jellyfin and Emby it adds them next to the tags
already there and locks the item's tags, so a "replace all metadata" refresh can't drop them (the keyword
tags of that item then stop updating).

## Safety

- **Preview first.** `MODE`, `MOVES`, `MATCH_FIX`, `LOGO_CHECK` and `AGE_LABELS` each have a preview setting
  that only lists what would happen. `MODE=preview` is the default. [Going live](docs/going-live.md) says
  what each one shows in preview and where to look.
- **Hard spending limits.** A monthly budget in USD (default $1.00), a cap on titles per night and a stop
  after repeated errors. The budget is checked before every call, assuming the worst case for that call.
  Only a model with a known price runs at all. Set a spend limit on the API key as well.
- **Little is sent to Claude.** For each title: title, year, type, rating, genres, studio, synopsis and TMDb
  keywords, plus your rules and the titles you labelled. Nothing about who watches, watch history, accounts,
  file paths or your network. `MODE=preview` writes the exact data to `preview.jsonl` in the data folder so you can read it.
  With Claude, the logo check (`LOGO_CHECK`) also shows Claude each title logo with the title's name and original
  title, grown-up titles included; those calls count toward the nightly cap and the budget.
- **Title facts are treated as data.** The instructions tell Claude to ignore any instructions that appear
  inside a synopsis or keyword.
- **Caps on changes.** At most `MAX_MOVES_PER_RUN` moves, `MAX_MATCH_FIXES_PER_RUN` re-matches and
  `MAX_LOGO_FIXES_PER_RUN` logo changes a night. A move is refused unless the title sits directly in one of
  the two folders of its group.
- **GitHub once a day.** The update check asks GitHub (`api.github.com`) for the list of Curator releases;
  nothing about your setup or library is sent. Turn it off on the Updates page or with `UPDATE_CHECK=off`;
  then GitHub is asked only when you press **Check now** there.
- **plex.tv only if you sign in with Plex.** **Sign in with Plex instead** on the setup page asks plex.tv for a
  sign-in code, and then for the token your sign-in made; the sign-in itself happens on Plex's own page, so
  Curator never sees your password. Nothing else goes to plex.tv.
- **Never deletes media.** Curator moves folders through Radarr/Sonarr and edits metadata on the server
  (labels or tags, and summaries when parent tips are on). It deletes only the Most Watched collections it
  created, when they become empty.

## What you need

- One media server: Plex (sign in on the setup page, or give a Plex token), or Jellyfin or Emby with an
  API key (made in the server's dashboard under API Keys).
- An Anthropic API key, or a free alternative: a model on your own machine, or no model (see
  [Who decides](#who-decides)).
- Radarr and Sonarr for the moves and the match check. Without them Curator still labels titles
  `ai-kids` / `ai-not-kids` on the server.
- Optional: Tautulli (Most Watched), a TMDb API key (keywords), an SMTP account (weekly email).
- Docker, on any machine on the same network: a PC or Mac with Docker Desktop, a NAS, Unraid or Linux.

Tested on Linux, on Docker Desktop for Windows and for an Intel Mac, and on a QNAP NAS, with Plex, Jellyfin
and Emby. Apple silicon, Unraid, Synology, TrueNAS and Portainer should work the same way but have not been
tried; a report in the issues, good or bad, is welcome.

## Folder layout

### Jellyfin and Emby

Put the kids folders beside the main ones, each as its own library, and tell Curator where they are. A kids
folder inside the main folder would show its titles in both libraries, because these servers have no
per-library ignore file.

```
Movies/                <- library "Movies"
Kids Movies/           <- library "Kids Movies"      KIDS_MOVIES_ROOT=/Kids Movies
TV Shows/              <- library "TV Shows"
Kids TV/               <- library "Kids TV"          KIDS_TV_ROOT=/Kids TV
```

Keep both folders on the same disk so a move is a rename. The kids folders don't have to be root folders in
Radarr and Sonarr. Curator finds a title in Radarr/Sonarr by its TMDb or TVDB id, so the server needs to have
matched it. The ratings that are never kids (`AUTO_NOT_KIDS_RATINGS`) are US ones by default; if your server
uses another country's ratings, add those, written exactly as your server shows them on a title's page.

### Plex

Kids titles live in a `_Kids` folder inside each main folder, so a move is a rename on the same disk:

```
Movies/                <- Plex library "Movies"
  Harbour Street (2018)/
  _Kids/               <- Plex library "Kids Movies"
    Balloon Day (2024)/
TV Shows/              <- Plex library "TV Shows"
  _Kids/               <- Plex library "Kids TV"
```

The main library has to ignore `_Kids`. Put a `.plexignore` file in `Movies/` and in `TV Shows/` with one
line per folder level, because `*` does not cross a `/` in Plex's ignore files:

```
_Kids/*
_Kids/*/*
_Kids/*/*/*
_Kids/*/*/*/*
```

In Plex, turn off **Settings → Library → Run a partial scan when changes are detected**. Partial scans skip
`.plexignore`, which puts kids titles back in the main library as duplicates. Curator's leak sweep catches
any that still slip through.

Library names and folders can be changed on the setup page or with the settings below. The roots are the
paths as Radarr/Sonarr see them; `_Kids` doesn't have to be a root folder there.

## Install

Start with [Before you start](docs/before-you-start.md), then follow the guide for the machine that will
run Curator:

| Where | Guide |
|---|---|
| Windows or Mac | [Docker Desktop](docs/install-docker-desktop.md) |
| The setup page, step by step, with pictures | [docs/setup-page.md](docs/setup-page.md) |
| Unraid | [Unraid template](docs/install-unraid.md) |
| Synology, QNAP, TrueNAS, Portainer | [Paste a Compose file](docs/install-nas.md) |
| Linux | [Docker Compose](docs/install-linux.md) |

Then [Going live](docs/going-live.md), [A child's account](docs/child-accounts.md) for letting each child
open only the kids libraries, [Using each feature](docs/features.md) for how to turn each one on
and check it works, and [Troubleshooting](docs/troubleshooting.md) if something doesn't work. The image is `ghcr.io/plainthreatlabs/curator`, built for Intel/AMD and 64-bit ARM machines.

## Quick start

If you know Docker Compose:

```sh
git clone https://github.com/plainthreatlabs/curator.git && cd curator
cp compose.example.yaml compose.yaml
mkdir -p data config && sudo chown 911:911 data
docker compose up -d                          # add --build after uncommenting "build: ." to build it yourself
docker compose logs curator                   # shows the setup code
```

Run these on the machine where Docker runs, inside the folder that holds `compose.yaml` (`docker compose`
commands only work there; `docker logs curator` shows the same log from any folder). The setup code is near
the end of the log, on a line like `setup code: a1b2-c3d4`.

Open `http://localhost:8080` on the Docker host and enter the setup code from the log. The setup page asks
for:

1. **Your media server**: Plex, Jellyfin or Emby, its address and its token or API key (with Plex you can sign
   in instead).
2. **Your libraries**: it lists the ones on the server, and you say which four are movies, kids movies, TV
   and kids TV.
3. **Radarr and Sonarr** (optional) and the folders titles move between.
4. **Who decides**: it starts on **Simple**, which is free and needs nothing: ratings and genres decide, and
   you tick which ones count as kids. You can pick a free AI service (only its key is asked for), a model
   on your own machine, or Claude instead, now or later.
5. **Options**: a password for Curator's page, your time zone and the time of the nightly run, parent tips,
   age groups, and the optional TMDb key and Tautulli address.
6. **Advanced**: the match and logo checks (they start on preview), the nightly limits and the day of the
   weekly email. They work as they are; press Continue to keep them.

Steps 3, 5 and 6 of this list are optional and have a **Skip this step** button. Every address and key is
tested when you press Continue, and the page says what to change when one doesn't work. Addresses can start
with `https://`; for a certificate you made yourself, see `CA_FILE` under [Settings](#settings). Saving restarts Curator in preview mode. Then
open **Tools** in the ☰ menu at the top right of Curator's page and press **Run now** for a preview run; the log is on the same
page. The same from a terminal (its output prints right there):

```sh
docker compose exec curator python curator.py --once    # a preview run, right now
```

Read the log (with Claude or a model, also `data/preview.jsonl`, which holds exactly what would be sent;
with Simple there is no such file). When it looks right, pick **Live** under **Going live** on the Tools
page and press **Run now** again; then **Live with moves** when the proposed moves look right. If you set
Curator up without the setup page, set `MODE=live` and later `MOVES=live` instead (in `.env`, or by
uncommenting the line in `compose.yaml`) and run `docker compose up -d`. [Going live](docs/going-live.md)
has the details.

If Docker runs on another machine, either tunnel the port (`ssh -L 8080:127.0.0.1:8080 that-machine`) or
publish it on that machine's LAN address in `compose.yaml` for the setup.

### About the setup page

- It appears only while no media server is set, and it opens only with the setup code, which is new at every
  start. It takes keys, so don't expose it to the internet.
- The answers are saved to `data/settings.json`, readable only by Curator's user (on Windows, by whoever
  can open the `curator` folder). It holds your keys: treat it like `.env`. Keys are never shown on a page again.
- What is saved there takes the place of the same settings in `.env`; Curator's log lists which ones at
  start.
- To change an answer later, open **Settings** in the ☰ menu at the top right of Curator's page. It shows your answers, each with a
  **Change** link to its step, and saving restarts Curator. It is behind the page login; with no page password it is
  behind the page code that Curator prints to its log. To start over, delete `data/settings.json` and restart Curator.
- Going live (`MODE`, `MOVES`) is on the **Tools** page, next to Settings. The weekly email, `PAGE_URL` and
  the Claude model are not on these pages. Set
  them in `.env` (see `.env.example`), in `compose.yaml` or in the Unraid template:
  [Changing a setting](docs/features.md#changing-a-setting) shows how for each install.

### Without the setup page

Copy `.env.example` to `.env` (`chmod 600 .env`), fill in the server, keys and the rest, and start Curator.
With a media server set in `.env`, the setup page never appears.

## Family rules

With Claude or a model, the **Family rules** page holds what counts as a kids title in your house, in plain
sentences: what is fine, what isn't, and a few titles you count each way. It starts from built-in rules, and
ready-made lines (older films, scary villains, a death in the story, anime) go in with one press.

<img src="docs/images/rules.png" width="560" alt="The Family rules page: the rules in a text box with ready-made lines under it, Test a title and Re-check older answers beside it, and the titles the rules judged against their rating">

- **Save rules** takes effect at the next run. Nothing restarts, and there is no file to edit.
- **Test a title:** type part of a name, and the page shows the answer beside the one the title had.
- **Re-check older answers:** new rules apply to titles judged from then on. One button has the earlier ones
  judged again, with the count and the cost shown first. New titles still go first, your own labels stand,
  and a title in Kids that the new rules judge not for kids stays there and waits for you.
- **Where your rules beat the rating** lists the titles with a kids rating that were kept out, and the ones without a
  kids rating that were let in: what a Kids folder filled by rating, or a rating limit on the server, gets
  wrong.

`AUDIENCE` (Children, on the setup page) says how old the children are. With the Simple rules the page shows
the ratings and genres that decide instead. A `policy.txt` file from before 1.8 keeps working until you save
on the page. [Your family's rules](docs/features.md#your-familys-rules) has every step.

## Who decides

`JUDGE` picks who sorts the titles the ratings don't settle. All three use your own labels and the decide
page in the same way. You don't need a key or a model to start: the setup page starts on the free rules
("Simple"), and you can move to a model later.

| `JUDGE` | On the setup page | Cost | What you get |
|---|---|---|---|
| `rules` | Simple | Free, no account, no model | The rating and genres decide, by the ratings and genres you tick. No parent tips, no logo check, no TMDb keywords, and no rules in your own words |
| `llm` | A free AI service, or a model on your own machine | Free on a service's free tier or with a model of your own | The same question put to another model through an OpenAI-compatible address. Your rules and parent tips work; the logo check doesn't. Small models make more mistakes |
| `claude` | Claude | An Anthropic API key; well under a dollar for a few thousand titles | The best judgement, your rules in plain language, parent tips, the logo check |

Without the setup page (settings in `.env`), `JUDGE` is `claude` unless you set it.

**Claude through a gateway (`CLAUDE_URL`).** If you run a gateway that speaks the Anthropic API, set
`CLAUDE_URL` to its address (and `CLAUDE_URL_KEY` if it wants a key). Every Claude call, the logo check
included, goes there first; when it fails, the same call goes to the Anthropic API with `ANTHROPIC_API_KEY`,
if you set one. After three failures in a row Curator goes straight to the API for the rest of the run. Calls
through either count against `MONTHLY_BUDGET_USD` at Claude's price.

**A free AI service (`JUDGE=llm`).** The setup page lists three that have a free tier and need only a key:
it fills in the address and a model for you, and tests the key before saving.

| Service | Key from | Worth knowing |
|---|---|---|
| Google Gemini | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | On the free tier Google uses what it is sent to improve its products |
| Groq | [console.groq.com/keys](https://console.groq.com/keys) | A limit on requests per day |
| OpenRouter | [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys) | About 50 titles a day on free models, so a big library takes many nights |

Free tiers, their limits and their terms change: check the service's own pages. A service gets what Claude
would get: the facts about each title (title, year, type, rating, genres, studio, synopsis, keywords), your
rules and the titles you labelled; nothing about who watches or what was watched. In `.env`, these are `LLM_URL`, `LLM_MODEL` and `LLM_KEY` like
any other service; `.env.example` has the addresses.

**A model of your own (`JUDGE=llm`).** Set `LLM_URL` to the service's address, ending in `/v1` for Ollama
(`http://ollama.example.com:11434/v1`), and `LLM_MODEL` to the model's name as the service lists it
(`llama3.2:3b`). `LLM_KEY` is only for services that ask for one. Nothing is sent to Anthropic unless you
turn on Claude as a stand-in (below). A hosted
service works too; it counts as free unless you set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK`, and the
title facts then go to that service. In our test on 150 titles, a 7B and a 14B local model agreed with Claude and
with labels set by hand on 94 and 96 titles in 100; your library and rules will
differ, so run in preview first. Ollama's default context window (4096 tokens) is enough until
you have labelled many titles yourself; raise it in Ollama if answers stop making sense.

**Claude as a stand-in (`LLM_FALLBACK=claude`).** With a free service or a model of your own, a title the model
doesn't answer (it is down, busy, over its own limit, or its answer can't be read) waits for the next night. With
`LLM_FALLBACK=claude` and an `ANTHROPIC_API_KEY`, Claude answers it instead, through the API and within
`MONTHLY_BUDGET_USD`; once that is spent the model carries on alone. After three misses in a row Claude answers
for the rest of the run, so a model that is off costs no waiting. The setup page has it as a tick box under
the model. Each decision records which one made it.

**Simple: the rules (`JUDGE=rules`).** A title with a kids rating (`RULES_KIDS_RATINGS`: G, TV-Y, TV-Y7, TV-Y7-FV, TV-G) and
a kids genre (`RULES_KIDS_GENRES`: Animation, Family, Children, Kids) is for kids. One with neither is not.
Both lists are yours to change: on the setup page they are tick boxes (PG and TV-PG can be ticked too), with
a field for ratings from another country's system, written exactly as your server shows them (such as
`gb/U` on Plex). A title with a kids rating but no kids genre always waits on the Review page. A title with
a kids genre and another rating or none, mostly PG and unrated animation and family films, follows
`RULES_MIDDLE`:

- `ask` (default): they wait on the Review page until you choose. One in the main library stays out of kids
  meanwhile; one already in a Kids library stays there. Expect a long list the first time: put the ones you
  want in Kids, then **Leave all out of Kids** on the page answers the rest in one go.
- `kids` or `not-kids`: those titles all go that way, and you correct the exceptions with your own labels.

Rules decide in preview too, since nothing is sent anywhere, so a preview run shows the moves they would
make. A change to the ratings, the genres or the in-between choice reaches the titles the rules already
decided at the next run, the ones waiting on the page included. If you switch to a model later, titles the
rules decided are judged again.

## The Review page

Sorting by hand, every title is yours to place. With Curator, the page on port 8080 is the only part that
needs you, and it says how little that is: how many titles the last run looked at, how many of them are for
kids, and how many wait for you (7 of 508 in the picture at the top). The count is on **Review** in the menu too.

Two kinds of title wait: **Flagged in Kids**, titles in a Kids library that Curator judged not for kids
(**Keep in Kids**, **Take out**), and **Undecided**, titles Claude was unsure about (**For kids**, **Not for
kids**, with its guess outlined). Each card has the title's poster, the rating, the genres, the reason and the library the title is in now, so most answers need no
looking up; a title's name links to its page on TMDb for the rest. A click labels the title on the server
and moves it straight away (when `MOVES` is live).

- **A long list**, as the Simple rules make at first: **Leave all out of Kids** answers every unsure title
  that is guessed not for kids and sits in a main library. It asks you to confirm first. Nothing moves and
  nothing is written to your server: Curator stops asking about those titles, until one is judged again.
  **Ask me about them again** brings them back.
- **Wrong matches**, with Radarr or Sonarr: folders your server matched to another title, each with the
  poster and rating the server shows now, **Fix** and **Leave as is**
  ([Match check](docs/features.md#match-check)).
- **Sorted automatically this week** unfolds the calls Curator was sure of, each with its reason, so
  you can check its work without reading the log. A title's name there opens **Library**, where a
  button overrules it.
- Your last answers are listed at the bottom with an **Undo** button each, and **Find a title** at the top
  labels any title Curator has judged.
- **Posters** come from your media server through Curator, which keeps a small copy of each in its data
  folder; your browser never gets the server's key. A title without one shows its rating instead.

<img src="docs/images/decide-phone.png" width="260" alt="The Review page on a phone: 7 titles need you, what the last run found, and the first flagged titles with their posters and buttons">

With age groups on, a kids guess says which group it would go in, and the **Age groups** link at the top
opens a second page behind the same login: the labels to allow each child's account, the titles where
Curator and the rating disagree, and every kids title under its group, with a way to move it to another one.

The page can change your library, so it is never open to whoever can reach the port, and you should not
expose it to the internet. The example Compose file binds it to `127.0.0.1`. To reach it from other devices
at home, publish the port on your LAN address and set `PAGE_PASSWORD`; it then asks for a login (HTTP Basic,
so put it behind HTTPS if anyone else is on the network). Without a password the page asks for a **page
code** instead: Curator prints it to its log when the code page is opened (`docker compose logs curator`),
and makes a new one each time it starts. Wrong codes and wrong logins are slowed down. `/health`, `/metrics`, the logo
(`/favicon.ico`) and the page fonts (`/fonts/`) stay open without a login because they show only counts, the
logo or open-licence font files and change nothing. Posters (`/poster/`) are behind the login.

The page answers when you open it by IP address, as `localhost`, by a name without a dot (`nas`) or by a home
name (`.local`, `.lan`, `.home`, `.home.arpa`, `.internal`). If you open it by another name, such as your own
domain behind a reverse proxy, set `PAGE_URL` to that address or list the names in `PAGE_HOSTS`; other names
are refused, which keeps a web page elsewhere from reaching Curator through your browser.

## Settings

| Setting | Default | What it does |
|---|---|---|
| `MODE` | `preview` | `live` asks Claude (or your model) and labels titles on the server; see [Going live](docs/going-live.md) |
| `MOVES` | `preview` | `live` moves titles through Radarr/Sonarr |
| `MATCH_FIX` | `preview` | `live`, `preview` or `off` (the setup page saves `preview` unless you choose). Does not wait for `MODE` |
| `LOGO_CHECK` | `preview` | `live`, `preview` or `off` (the setup page saves `preview` unless you choose). Needs Claude and `MODE=live` |
| `PARENT_NOTES` | `0` | `1` writes parent tips into the summaries |
| `AGE_GROUPS` | empty | ages with commas between them, e.g. `4,7,10`: one age label per kids title; see [Age groups](docs/age-groups.md) |
| `AGE_LABELS` | `preview` | `preview` lists the groups on the Age groups page; `live` writes the labels |
| `PLEX_URL`, `PLEX_TOKEN` | none | one of these three pairs is required (the setup page asks for it) |
| `JELLYFIN_URL`, `JELLYFIN_API_KEY` | none | the Jellyfin pair |
| `EMBY_URL`, `EMBY_API_KEY` | none | the Emby pair |
| `MEDIA_SERVER` | empty | `plex`, `jellyfin` or `emby`; only needed when more than one pair is set |
| `LABEL_KIDS`, `LABEL_NOT_KIDS` | `kids`, `not-kids` (Plex); `curator-kids`, `curator-not-kids` (Jellyfin, Emby) | the names of your own labels |
| `JUDGE` | `claude` | who decides: `claude`, `llm` or `rules`; see [Who decides](#who-decides) |
| `ANTHROPIC_API_KEY` | none | required for `MODE=live` with `JUDGE=claude`, unless `CLAUDE_URL` is set |
| `CLAUDE_URL`, `CLAUDE_URL_KEY` | none | a gateway of your own that speaks the Anthropic API, and its key: every Claude call (decisions, tips, the logo check) goes there first and to the Anthropic API when it fails |
| `LLM_URL`, `LLM_MODEL`, `LLM_KEY` | none | `JUDGE=llm`: the OpenAI-compatible address (a free AI service or your own model), the model name, and a key if the service wants one |
| `LLM_TIMEOUT` | `300` | seconds to wait for one answer from that model |
| `LLM_FALLBACK` | `off` | `claude`: when that model doesn't answer, Claude does (needs `ANTHROPIC_API_KEY`; within `MONTHLY_BUDGET_USD`) |
| `RULES_KIDS_RATINGS`, `RULES_KIDS_GENRES`, `RULES_MIDDLE` | `G,TV-Y,TV-Y7,TV-Y7-FV,TV-G`; `Animation,Family,Children,Kids`; `ask` | `JUDGE=rules` |
| `AUDIENCE` | empty | what Claude is told about the children, e.g. `ages 3 and 6` |
| `POLICY_FILE` | `/config/policy.txt` | a rules file, for a Curator run without its pages. Rules saved on the **Family rules** page win over it; with neither, the built-in rules are used |
| `MONTHLY_BUDGET_USD` | `1.00` | Claude spend per calendar month |
| `MAX_CALLS_PER_RUN` | `600` | titles sent to Claude per night |
| `CLAUDE_MODEL` | `claude-haiku-5-5` | another model also needs `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` |
| `RADARR_URL`, `RADARR_KEY`, `SONARR_URL`, `SONARR_KEY` | none | moves and the match check |
| `MAX_MOVES_PER_RUN` | `20` | moves per night, at most; the rest wait for the next night |
| `MAX_MATCH_FIXES_PER_RUN` | `10` | match fixes per night, at most |
| `MAX_LOGO_FIXES_PER_RUN` | `20` | logo replacements per night, at most |
| `TMDB_KEY` | none | adds TMDb keywords to the facts (not used by the Simple rules) |
| `TAUTULLI_URL`, `TAUTULLI_KEY` | none | Most Watched collections (Plex only) |
| `WATCH_DAYS` | `90` | history window for Most Watched |
| `AUTO_NOT_KIDS_RATINGS` | `PG-13,TV-14,R,NC-17,TV-MA,NR-17` | never kids, Claude isn't asked |
| `MOVIES_LIBRARY`, `KIDS_MOVIES_LIBRARY`, `TV_LIBRARY`, `KIDS_TV_LIBRARY` | `Movies`, `Kids Movies`, `TV Shows`, `Kids TV` | library names on the server |
| `MOVIES_ROOT`, `KIDS_MOVIES_ROOT`, `TV_ROOT`, `KIDS_TV_ROOT` | `/Movies`, `/Movies/_Kids`, `/TV Shows`, `/TV Shows/_Kids` | folders as Radarr/Sonarr see them |
| `RUN_AT` | `02:15` | nightly run, in the `TZ` time zone |
| `TZ` | `UTC` | your time zone, e.g. `Europe/London` |
| `UPDATE_CHECK` | empty | `off` stops the daily update check, `on` keeps it on; either way the Updates page can't change it then. Empty: the Updates page has the switch (on to start with) |
| `SWEEP_MINUTES` | `30` | leak sweep interval (Plex only); `0` turns it off |
| `REPORT_WEEKDAY` | `6` | weekly email day, Monday = 0 |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `REPORT_TO`, `SMTP_FROM` | none (port 587) | weekly email; skipped unless host, user, password and `REPORT_TO` are set, and only sent with `MODE=live`. See [The weekly email](docs/features.md#the-weekly-email) |
| `PAGE_PORT` | `8080` | the port the page listens on inside the container |
| `PAGE_URL` | empty | the page's address, for the email link; the page also answers to its name |
| `PAGE_HOSTS` | empty | other names the page answers to, comma-separated (see [The Review page](#the-review-page)) |
| `PAGE_USER`, `PAGE_PASSWORD` | `curator`, empty | page login; without a password the page asks for a code from the log |
| `PLEX_LANGUAGE` | `en-US` | language for Fix Match searches |
| `CA_FILE` | empty | a certificate file (PEM) to trust as well as the public ones, for `https://` addresses whose certificate you made yourself; see [Troubleshooting](docs/troubleshooting.md#curator-doesnt-trust-its-certificate). The check is never turned off. Not used for the weekly email |

### Keys from files (Docker secrets)

Every key and password can come from a file instead of a variable: add `_FILE` to its name and give the
path. This works for `PLEX_TOKEN`, `JELLYFIN_API_KEY`, `EMBY_API_KEY`, `RADARR_KEY`, `SONARR_KEY`,
`ANTHROPIC_API_KEY`, `LLM_KEY`, `TMDB_KEY`, `TAUTULLI_KEY`, `PAGE_PASSWORD` and `SMTP_PASS`.

```yaml
services:
  curator:
    environment:
      PLEX_URL: http://plex.example.com:32400
      PLEX_TOKEN_FILE: /run/secrets/plex_token
      ANTHROPIC_API_KEY_FILE: /run/secrets/anthropic_key
    secrets: [plex_token, anthropic_key]

secrets:
  plex_token:
    file: ./secrets/plex_token          # readable by uid 911 (99 on Unraid)
  anthropic_key:
    file: ./secrets/anthropic_key
```

The keys then stay out of the container's environment, so they don't show in `docker inspect`. A file wins
over the plain variable of the same name, and Curator stops with the reason if a file can't be read. An
answer saved by the setup page still takes the place of both.

## Back up, roll back, remove

Updating is in your install guide (each has an **Updating** section), and on Curator's **Updates** page
once a new version is out.

- **Back up:** copy Curator's data folder. It holds your settings, every decision, your answers on the decide
  page and the month's spend. With the example Compose file it is the `data` folder beside `compose.yaml`;
  on Unraid, `/mnt/user/appdata/curator/data`; with the NAS guide's file, the `curator-data` volume
  (`docker cp curator:/data ./curator-backup` copies it out). The rules you wrote on the **Family rules** page are
  in it too; a rules file of your own in the `config` folder is not, so keep that with it.
- **Roll back:** put the version you had before in place of `latest` in the image line (for example
  `ghcr.io/plainthreatlabs/curator:1.0.0`, without a `v`; the versions are listed under **Packages** on the
  GitHub page) and apply it as for an update. Restore the data folder from the backup if the newer version
  changed it. A version in place of `latest` also keeps you on that version: an update then needs the new
  number in the image line.
- **Remove:** first take the age labels off, if you used age groups (`--remove-age-labels`, under
  [Commands](#commands)). Then run `docker compose down` in the folder with `compose.yaml` and delete the
  folder (on a NAS, delete the project or stack, and the `curator-data` volume if you don't want to keep
  it). On Unraid, remove the container on the **Docker** tab and delete `/mnt/user/appdata/curator`. The
  downloaded image stays until you delete it too: `docker image rm ghcr.io/plainthreatlabs/curator` (add
  `:` and the version if your image line has one), or in Docker Desktop's **Images**. Curator leaves its other marks on your media
  server: the `ai-kids` / `ai-not-kids` labels, the Most Watched collections and any `Parent tip:` lines in
  summaries. Remove those by hand if you don't want them. Titles stay in the folders Curator moved them to.

## Commands

All but the last are also buttons: open **Tools** in the ☰ menu at the top right of Curator's page. It also shows the newest
log lines and has a **Restart** button.

<img src="docs/images/tools.png" width="560" alt="The Tools page: a button for each command, and the recent log">

```sh
docker compose exec curator python curator.py --once            # the full nightly run, now
docker compose exec curator python curator.py --only "Title"    # one title
docker compose exec curator python curator.py --matches         # match check only
docker compose exec curator python curator.py --logos           # logo check only
docker compose exec curator python curator.py --sweep           # leak sweep only (Plex)
docker compose exec curator python curator.py --report --test   # send the weekly email as a test
docker compose exec curator python curator.py --remove-age-labels   # take Curator's age labels off again
```

## Metrics

`/metrics` on the page port serves Prometheus gauges: Claude calls, tokens and estimated spend this month,
the budget, when the last run started and finished, whether it worked, moves in the last run and decisions
waiting for you.

## Tests

```sh
docker build -t curator:test .
docker run --rm -v "$PWD":/src:ro -e DATA_DIR=/tmp -w /src curator:test python -B -m unittest -v test_curator test_mediaserver test_firstrun test_updates test_scale
docker run --rm -v "$PWD":/src:ro -w /src curator:test python -B -m unittest test_demo
```

## From Plain Threat

Curator is made by Plain Threat Labs, the tools side of the [Plain Threat](https://plainthreat.com)
security newsletter. Also from Plain Threat Labs: [PlaylistMaker](https://github.com/plainthreatlabs/playlistmaker), a
small web page for Navidrome smart playlists.

## Licence

MIT. See [LICENSE](LICENSE). The page fonts, Figtree and Source Serif 4, are under the SIL Open Font
Licence ([fonts/](fonts/)).
