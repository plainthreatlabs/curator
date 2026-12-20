# The setup page, step by step

The setup page opens the first time Curator starts. It asks its questions one step at a time, tests each
answer when you press the button, and tells you what is wrong if a test fails. Nothing is saved until the
last step, and you can go back to any step from the line at the top.

Each step has a **Guide to this step** link at the top right that opens this page at the right place, and
some boxes end their grey help text with a **More** link to the guide for that feature. The links open in a
new tab, so your answers stay where they are. Once you have picked your media server, the help text and its
links are about that server: where its key is, how to add a library in it, how to restrict an account.

The Radarr and Sonarr, Options and Advanced steps are optional and have a **Skip this step** button beside Continue. Skipping tests nothing
and leaves the step as it is; you can fill it in later from Settings. Options gets its button once a time
zone is chosen (see [6. Options](#6-options)).

The pictures show made-up addresses. Yours will be the addresses of your own servers.

## The setup code

<img src="images/setup-code.png" width="560" alt="The page asking for the setup code">

Type the code from Curator's log (a line like `setup code: a1b2-c3d4`). Your install guide says where the
log is; on any install, `docker logs curator` in a terminal on the machine where Docker runs shows it. The code is new every time Curator starts.

## 1. Your media server

<img src="images/setup-server.png" width="560" alt="Step 1: choosing Plex, Jellyfin or Emby and giving its address and key">

Choose Plex, Jellyfin or Emby, and give its address with the port and its token or API key. The grey text
under the key box says where to find it on the server you picked. Give the address you use in a browser,
not `localhost`.

With Plex you can skip the token: press **Sign in with Plex instead**, and Plex's own sign-in page opens in
a new tab. Sign in there, then come back to the setup tab and press **Test and continue** with the token box left empty. Curator never sees
your password, and the sign-in shows in Plex under **Authorized Devices** as Curator, where you can remove it.
This is the only time the setup page talks to plex.tv.

An address can start with `https://` here and on every later step. If the server uses a certificate you
made yourself, Curator has to be given that certificate first:
[Troubleshooting](troubleshooting.md#curator-doesnt-trust-its-certificate) says how.

## 2. Your libraries

<img src="images/setup-libraries.png" width="560" alt="Step 2: four lists to pick the main and kids libraries">

Curator lists the libraries it found. Pick the main and the kids library for movies and for TV. The two
kids libraries have to exist already. If no library looks like a kids one, the page lists the steps to make
it on your server; do them there and press **Look again**.

## 3. Radarr and Sonarr

<img src="images/setup-arr.png" width="560" alt="Step 3: addresses and API keys for Radarr and Sonarr">

Optional. With them, Curator moves titles between the main and kids folders. Without them it still decides
and labels every title and moves nothing. Leave an address empty to go without that one, or press **Skip
this step** to go without both.

## 4. Folders

<img src="images/setup-folders.png" width="560" alt="Step 4: the main folder and the kids folder for movies and TV">

Only shown if you gave Radarr or Sonarr. Pick the main folder from the list and type the kids folder, as
Radarr and Sonarr see them. Curator suggests the usual layout. It asks Radarr or Sonarr whether they can see
each kids folder, so a typo shows here and not at the first live run: make the folder first (it can be empty).

## 5. Who decides

<img src="images/setup-who.png" width="560" alt="Step 5: Simple is picked, with tick boxes for the kids ratings and kids genres">

The step starts on **Simple**, which is free and needs no key, account or model. You can press Continue as
it is, and change your mind later in Settings. The page shows only the part that goes with your choice:

- **Simple**: ratings and genres decide. Tick the ratings and genres your family counts as kids (the usual
  ones are ticked already), add ratings from another country's system if you use one, and say what happens
  to the in-between titles.
- **A free AI service, or a model on your own machine**: pick Google Gemini, Groq or OpenRouter and paste
  its key; the page says where to make one, and fills in the address and a model itself. Or pick "My own"
  and give the address and model name of Ollama, LM Studio or a similar service. Tick **If the model doesn't
  answer, ask Claude instead** to have Claude take the titles the model misses (down, busy, over its limit);
  the page then asks for an Anthropic API key and a monthly budget, as for Claude.
- **Claude**: an Anthropic API key (you can add it later) and a monthly budget. If you run a gateway that
  speaks the Anthropic API, tick **I run a gateway of my own** and give its address (and key): Curator asks
  it first and the API when it fails. Most people leave it unticked.

With a model or Claude, the page also asks how old the children are.

The README explains the three under [Who decides](../README.md#who-decides).

## 6. Options

<img src="images/setup-options.png" width="560" alt="Step 6: time zone, run time, page password and optional keys">

Your time zone, when the nightly run happens, and a password for Curator's page.

The time zone box starts empty if Curator's container is on UTC or has no time zone of its own (the example
Compose files start on UTC). Start typing a city and pick yours; this step has no **Skip this step** button
until you have. Type `UTC` to keep UTC. A container given its own time zone, like Unraid's, starts on that.

Set a password if anyone else on your network could open the page: at least 10 characters, typed twice.
Without one, the page asks for a code from Curator's log instead, a new one each time Curator starts. The
browser you save the setup in stays signed in through the restart that follows; another browser is asked for
the code, which is on a line that starts with `page code:`, not the setup code. The other boxes are optional:

- **Write parent tips into the summaries** (not shown with Simple, which writes no tips): the tips are on
  the **Parent tips** page either way; ticked, each one also goes at the top of its title's summary. See
  [Parent tips](features.md#parent-tips).
- **TMDb API key** (not shown with Simple): adds keywords to what Claude or your model is told about a title.
- **Tautulli address and API key** (Plex only): for the
  [Most Watched collections](features.md#most-watched-collections).

**Age groups** is one of the optional boxes, for children far apart in age: their ages with commas between
them, like `4, 7, 10`. Curator then labels each kids title for the youngest group it suits, and its Age groups
page shows which labels to allow on each child's account. Leave it empty with one child, or children close in
age. [Age groups](age-groups.md) explains it.

## 7. Advanced

The values already there suit most libraries; press **Continue** or **Skip this step** to keep them. What
is on this step. A setting that would do nothing in your setup isn't shown:

- **Wrong matches** and **Wrong title logos**: each is Preview, Live or Off. Preview lists what Curator would
  fix in its log and fixes nothing; the wrong matches are also on the Review page, where **Fix** fixes one. Leave both on Preview for now; [Going live](going-live.md) says when to
  change them. The match check is shown only with Radarr or Sonarr, and the logo check only with Claude.
- **Age group labels**: only shown if you entered age groups on the Options step. It starts on Preview, which lists
  the groups on Curator's Age groups page and labels nothing.
- **Limits**: the most titles Curator sends to Claude (or your model), moves, re-matches and gives a new logo
  in one night. Anything over a limit waits for the next night. Each is shown only where it applies: moves and
  re-matches with Radarr or Sonarr, new logos with Claude. On Plex this step also has the minutes between
  leak sweeps and the days of watch history for Most Watched.
- **Weekly email on**: the day of the weekly email. Shown only once the email itself is set up, which is
  done outside this page; see [The weekly email](features.md#the-weekly-email).

## 8. Check and save

<img src="images/setup-review.png" width="560" alt="Step 8: a summary of every answer, in two parts, and the save button">

A summary of your answers. **Save and start Curator** restarts Curator in preview mode: it reads your
library and lists what it would do, and changes nothing. [Going live](going-live.md) is the next guide.

Curator sorts the titles; who may open which library is set on your media server.
[A child's account](child-accounts.md) shows how for Plex, Jellyfin and Emby.

## Changing an answer later

Open **Settings** in the ☰ menu at the top right of Curator's page. It shows the same summary, in two parts
(**Connections and schedule** and **What Curator does**), with a **Change** link beside each answer. A feature you haven't
switched on says in one line under it what it would do for you, with a link to its guide. Saving restarts
Curator with the new answer.

Going live is on the **Tools** page, in the same row (see [Going live](going-live.md)). A few
settings are not on any page: the weekly email and some others.
[Changing a setting](features.md#changing-a-setting) says where those go on each install.

<img src="images/settings.png" width="560" alt="The Settings page: the summary in two parts, a Change link beside each answer, and a line under each feature that is off">
