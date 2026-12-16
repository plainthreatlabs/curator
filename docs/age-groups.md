# Age groups: a different set of titles for each child

A kids library is one list for every child. What suits a ten-year-old can be too much for a four-year-old,
and media servers can only tell them apart by rating, which is a poor guide (a G film can have a frightening
villain; a PG one can be gentle).

With age groups on, Curator labels each kids title with the youngest group it suits, and you let each
child's account see only the labels up to their age. Nothing else changes: the kids / not-kids decisions,
your libraries and the moves stay as they are. It is off until you set it.

If you tag titles for the youngest child by hand today, this is the same idea without the tagging: every
kids title gets its age label, including the ones added after tonight.

<img src="images/ages.png" width="520" alt="The Age groups page: kids titles listed under From age 4 and From age 7, each with a menu to move it to another group">

## How it works

1. You choose the groups, for example `4, 7, 10`.
2. The question Curator already asks about each title gets one more answer: the youngest age at which most
   children could watch it comfortably, judged by what happens in it, not by its rating.
3. Each kids title gets **one** label, for the youngest group that is old enough: a title from age 5 gets
   `age-7`. A title older than every group, or with no age yet, goes to the oldest group.
4. On the server, each child is allowed the labels up to their age. A 7-year-old gets `age-4` and `age-7`.

| Curator says | Groups `4, 7, 10` | Label |
|---|---|---|
| from age 2 | youngest group that is at least 2 | `age-4` |
| from age 6 | youngest group that is at least 6 | `age-7` |
| from age 8 | youngest group that is at least 8 | `age-10` |
| from age 12 | older than every group | `age-10` |

## Turn it on

**On the setup or Settings page:** the **Options** step has an **Age groups** field. Enter the ages with
commas between them. The **Advanced** step then shows **Age group labels**, which starts on Preview.

**In `.env`:**

```sh
AGE_GROUPS=4,7,10
AGE_LABELS=preview
```

Then restart Curator (`docker compose up -d`).

**Start in preview.** With `AGE_LABELS=preview` Curator works out every group and writes no label. After the
next nightly run (or **Run now** on the Tools page), open Curator's page and open
**Age groups** at the top: every kids title is listed under its group. When the list looks right, set
`AGE_LABELS=live` (or choose Live on the Advanced step) and the next run labels the titles.

Good to know:

- Turning this on asks Claude (or your model) **once more** about each kids title that has no age yet. That
  stays within `MAX_CALLS_PER_RUN` and `MONTHLY_BUDGET_USD`, so a big library can take a few nights. With
  Claude Haiku this costs about a cent per hundred titles.
- `MODE` has to be `live` for the asking and the labelling. While `MODE` is on preview no title has been
  asked about, so the Age groups page shows only the kids titles you labelled yourself, in the oldest group.
- Going from preview to live costs nothing more: Curator labels from the ages it already has.
- One thing is not held back by preview: a group **you** choose on the Age groups page is labelled on the
  server at once, because it is your own choice. The note at the top of the page says so.
- Before the first run with age groups, Curator copies `data/decisions.json` to
  `data/decisions.before-age-groups.json`.
- With `JUDGE=rules` there is no model to ask, so the age comes from the rating: TV-Y is 2, G and TV-G are
  5, TV-Y7 is 7, PG and TV-PG are 8.

## Your own choice wins

If you disagree with a group, change it. Curator keeps your choice, puts it back after a move, and never
overwrites it.

- **On Curator's Age groups page:** pick another group next to the title and press Change. The title is
  labelled straight away and marked "your choice". "Curator's choice" hands it back.
- **On the server:** replace the title's `age-` label (Plex) or tag (Jellyfin, Emby) with the one you want.
  Curator notices at its next run. Remove your label and Curator's comes back.

An age label of your own also stays on a title that is *not* in the kids library. That is how you open one
older title to one child without moving it.

## Restrict each child's account

Do this once per child. The menu names below can differ a little between server versions.

### Plex

Needs Plex Pass, and works for managed users and for friends you share with.

1. Settings, then **Manage Library Access** (called Users & Sharing in older versions).
2. Choose the child, then **Restrictions**.
3. For Movies and for TV Shows, under **Allow only labels**, enter the labels for their age: `age-4` for the
   youngest, `age-4, age-7` for the next, and so on.
4. Save. Share the kids libraries with that child as before.

### Jellyfin

1. Dashboard, **Users**, choose the child, then **Parental Control**.
2. Under **Allow items with tags**, add the tags for their age (`age-4`, `age-7`).
3. Save.

### Emby

1. Settings, **Users**, choose the child, then **Parental Control**.
2. In the tags section, choose the mode that **allows only** items with the tags you list, and add the tags
   for their age (`age-4`, `age-7`).
3. Save.

Do this only after `AGE_LABELS` is on live and a run has written the labels. Before that no title has a
label, so a restricted child would see an empty library.

Then sign in as the child and check that a title from an older group is not there.

A child restricted this way sees **only** labelled titles. A new kids title therefore appears for them after
the nightly run that labels it, not the moment it is added.

## Turning it off

- Empty `AGE_GROUPS` (or the Age groups field) and restart: Curator stops labelling. Labels already written
  stay until you remove them.
- To take Curator's age labels off again:

  ```sh
  docker compose exec curator python curator.py --remove-age-labels
  ```

  Your own age labels are left alone. Lift the restriction on each child's account first, or they will see
  nothing.

## What it does not do

- No teen group yet: titles rated PG-13, TV-14 and above are never sent to Claude, so they get no age.
- It does not change the rating shown on the server.
- It does not read age tags you made yourself under other names (`little-ones`, `big-kids`): rename them to
  `age-4` and so on before going live. A setting for this is planned: see the [roadmap](../ROADMAP.md).
