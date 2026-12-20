# Age groups: a different set of titles for each child

A kids library is one list for every child. What suits a ten-year-old can be too much for a four-year-old,
and media servers can only tell them apart by rating, which is a poor guide (a G film can have a frightening
villain; a PG one can be gentle).

With age groups on, Curator labels each kids title with the youngest group it suits, and you let each
child's account see only the labels up to their age. Nothing else changes: the kids / not-kids decisions,
your libraries and the moves stay as they are. It is off until you set it.

If you tag titles for the youngest child by hand today, this is the same idea without the tagging: every
kids title gets its age label, including the ones added after tonight.

<img src="images/ages.png" width="520" alt="The Age groups page: for each child's account the labels to allow and how many titles they give, then an old G film Curator put from age 10 and the titles it put younger than their rating, each with the reason">

## Do you need it?

Not if you have one child, or children close in age. A Kids Movies and a Kids TV library that only their
accounts can see does the job ([Child accounts](child-accounts.md)), and Curator keeps those two right without
age groups. Leave this off.

Age groups are for children far enough apart that the youngest shouldn't see everything the eldest can: a
four-year-old and a ten-year-old, say.

## Why not a library per child?

That works, and many families do it: a library for the youngest, another for the older ones, and the older
child's account sees both. Moving a child up is then one more library on their account; with age groups it is
one more label. Where a library per age gets harder:

| | A library per age, filled by hand | Age groups |
|---|---|---|
| A new title | Someone picks the right folder in Radarr or Sonarr as it is added. A request usually lands in the default folder and waits until you move it | Curator labels it in the nightly run, whoever added it |
| Which age a title suits | You decide, one title at a time, or go by the rating | Claude or your model decides by what happens in it. You change any you disagree with |
| A title in the wrong group | Move its files to the other folder | Choose another group on Curator's Age groups page. Nothing moves |
| The older child's home screen | One library per age, with a film series split across them | One Kids Movies and one Kids TV library |
| Tags added by hand for the youngest | Every new title needs one, which gets harder as the library grows | Every kids title gets its age label, including the ones added after tonight |

## Why not the server's rating limit?

Plex (with Plex Pass), Jellyfin and Emby can limit a child's account to a highest rating. That goes by the
rating alone: an old film rated G with a frightening villain gets through, and a gentle PG film is kept out.
With Claude or a model of your own, age groups go by what happens in the title instead.

With the free Simple rules, Curator takes the age from the rating too, so a rating limit does about the same
job. Age groups pay off with Claude or a model.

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
**Age groups** at the top: every kids title is listed under its group. Above the lists:

- **Each child's account** has a line per group: the labels to allow a child of that age, and how many
  titles they give.
- **Where Curator and the rating disagree** lists the kids titles in an older or a younger group than their
  rating would put them in, each with the reason and its parent tip. These are the titles a rating limit
  on the server gets wrong. It counts US ratings only, and isn't shown with the Simple rules, where the age
  is the rating.

When the list looks right, set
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
- A title deleted from the server leaves the page and the counts after the next nightly run. A group you
  chose for it is kept, and goes back on the title if it returns.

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

Do this once per child. The labels to allow each child are on Curator's Age groups page, under **Each
child's account**, with any label of yours that sits between two groups. The menu names below can differ a
little between server versions.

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
