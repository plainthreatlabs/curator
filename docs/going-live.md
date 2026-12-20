# Going live

Curator starts in preview: it works out what it would do, shows you, and leaves your library alone. Going
live means turning its switches on, one at a time, after you have looked at what each would do.

## The switches

There are five. Each one covers one kind of change, and each can be on preview while the others are live.

| Switch | On preview | On live | Where you see the preview |
|---|---|---|---|
| `MODE` | Nothing is sent to Claude or your model. No label, parent tip or collection is written. | Titles are judged and labelled `ai-kids` / `ai-not-kids` on the server. | With Claude or a model, `preview.jsonl` in the data folder holds exactly what would be sent, and the log says how many titles. With Simple nothing is sent and there is no such file: the log shows each call. |
| `MOVES` | Nothing is moved. | Titles move between the main and kids folders through Radarr and Sonarr. | The log has a line `would move to Kids Movies: Title` for each one. |
| `MATCH_FIX` | Wrong matches are listed, not fixed, unless you press **Fix** on one. | Wrong matches are fixed each night. | **Wrong matches** on the Review page, log lines starting `match:`, and `matches.json` in the data folder. |
| `LOGO_CHECK` | Wrong title logos are listed, not replaced. | Wrong logos are replaced. | The log, and `logo_fixes.json` in the data folder. |
| `AGE_LABELS` | Age groups are worked out, no label is written. | Each kids title gets its `age-` label. | Curator's **Age groups** page. |

`MATCH_FIX` and `LOGO_CHECK` can also be `off`. `AGE_LABELS` only matters when you use
[age groups](age-groups.md).

Things to know before you start:

- **`MODE` comes first.** The judging, the logo check and the age groups all need `MODE` on live, because
  they need answers from Claude or your model. Until then those three do nothing, whatever their own switch
  says. That includes the **Check logos** button and `--logos`.
- **`MOVES` and `MATCH_FIX` do not wait for `MODE`.** With `MOVES` on live, every title Curator already has a
  call for is moved even while `MODE` is on preview: titles you labelled yourself, titles judged earlier,
  and, with Simple, every title the rules decide. With `MATCH_FIX` on live, wrong matches are fixed even while `MODE`
  is on preview. Both are on preview unless you set them.
- **Three things have no preview**, because they are your own action or a repair:
  - A button on the Review page labels the title at once (and moves it, when `MOVES` is live).
  - A group you choose on the Age groups page is labelled at once.
  - On Plex, the leak sweep asks Plex to rescan the main library when a kids title shows up in it twice.
    Set **Minutes between leak sweeps** to 0 on the **Advanced** step of Settings to turn it off (`SWEEP_MINUTES=0` without
    the setup page).
- **Nothing is asked twice.** Answers are kept. When you later turn on `MOVES` or `AGE_LABELS`, Curator
  uses the answers it already has and does not pay for them again.
- **Simple, the rules** (`JUDGE=rules`) sends nothing anywhere, so the rules decide in preview too and the log
  shows the moves they would make.

## The order to turn them on

1. **Look at the preview run.** After setup, press **Run now** on the Tools page and read the log there.
   With Claude or a model, `preview.jsonl` in Curator's data folder shows exactly what would be sent (the
   `data` folder beside `compose.yaml`; on a NAS install, run `cat /data/preview.jsonl` in the container's
   console).
2. **Turn on `MODE`.** Curator judges and labels every title. Nothing moves yet. Give it a few days: look at
   the labels on your server and settle the unsure titles on the Review page.
3. **Turn on `MOVES`** when the `would move to` lines in the log look right. Titles already in a Kids folder
   that Curator doubts are listed as `stay and wait for you on the page`: they won't move.
4. **Match check and logo check**, when their lists look right. These two are on the **Advanced** step of
   the Settings page (**Wrong matches** and **Wrong title logos**: Preview, Live or Off), or `MATCH_FIX` and
   `LOGO_CHECK` in `.env`.
5. **Age group labels**, if you use age groups, when the Age groups page looks right. Also on the
   **Advanced** step, or `AGE_LABELS` in `.env`. See [Age groups](age-groups.md).

## Where MODE and MOVES are

**If you used the setup page:** open Curator's page, open **Tools** in the ☰ menu at the top right and look under
**Going live**. Pick **Preview**, **Live** (`MODE`) or **Live with moves** (`MODE` and `MOVES`) and press
**Change**. The page asks once more before anything goes live, then Curator restarts with the new choice.
Going back to Preview works the same way. What you pick there wins over `MODE` and `MOVES` set anywhere
else.

If you set Curator up with a `.env` file or in your container app instead, and have never used **Going
live** on the Tools page, the switches are where you put your other settings:

**Docker Desktop, Linux, or a NAS (a Compose file):** open `compose.yaml` in a text editor. Under
`environment:` there are two lines that start with `#`:

```yaml
      # MODE: live
      # MOVES: live
```

Remove the `#` (keep the spaces in front so the line stays lined up with `TZ`), save, and apply it:

```
docker compose up -d
```

On a NAS, edit the project or stack in the container app and redeploy it. If you keep your settings in a
`.env` file, you can set `MODE=live` there instead; a line in `compose.yaml` wins over `.env`.

**Unraid:** on the **Docker** tab click Curator's icon, choose **Edit**, change **Mode** (and later
**Moves**) to `live`, and click **Apply** (only if you never used Going live on the Tools page).

To check which mode Curator is in, read the last line of its log at start: `waiting for 02:15 daily
(mode=live)`.

## After turning on MODE

Run it once now rather than waiting for the night: press **Run now** on the Tools page, or type this (your
install guide says where):

```
docker compose exec curator python curator.py --once
```

With Claude or a model of your own, the first live run sends every undecided title to it, up to 600 a
night, and with Claude it stops when the monthly budget is reached. Later runs only look at new arrivals.
The last line of the run says how many titles were sent and what has been spent this month.

Then open Curator's page. The line under the title says how many titles wait for you out of how many the
run looked at. Titles it was unsure about wait there with two buttons each, and so do titles already in a
Kids library that it thinks aren't for kids: it leaves those where they are until you choose. If the list
is long, as with the Simple rules, see [A long list](features.md#the-review-page).

<img src="images/decide.png" width="560" alt="The Review page: 7 titles need you. Two flagged in the Kids library, then five undecided ones, each with its poster, rating, genres and the reason, then two wrong matches">

If you set up the [weekly email](features.md#the-weekly-email), it tells you when something is waiting:

<img src="images/email.png" width="560" alt="The weekly email: titles to review, judged and moved">

## Changing your mind

- If you went live on the Tools page, pick **Preview** there and press **Change**; a setting in
  `compose.yaml`, `.env` or the Unraid template no longer counts once the Tools page has been used.
  Otherwise put the `#` back (or choose `preview` on Unraid) and apply it. Curator stops changing things.
  Labels already written and titles already moved stay as they are.
- To overrule Curator on one title, find it with **Find a title** at the top of Curator's page, or label it yourself on
  the media server; see [Your own labels](features.md#your-own-labels). Your label always wins.

Next: [Using each feature](features.md).
