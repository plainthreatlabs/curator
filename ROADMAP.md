# Roadmap

What is planned for Curator. Nothing here has a date. If one of these would help you, or you want something
that is not listed, say so in the issues: requests decide what comes first.

## Planned

### Use the age tags you already have

For anyone who already tags kids titles by hand (for example `little-ones`) and lets a child's account see only
those tags.

Today [age groups](docs/age-groups.md) only count a tag named `age-<number>` as your own choice. Tags with
other names are left alone, so before going live you would rename yours to `age-4`, `age-7` and so on.

The plan is a setting that names your tags and the group each one means. You set it on the setup or
Settings page, next to Age groups (or in `.env`):

```sh
AGE_TAGS=little-ones=4,big-kids=7
```

- A title with one of these tags counts as your own choice of that group. Curator adds the `age-` tag and
  never changes it.
- Your tags stay as they are, so each child's account keeps working until you switch it to the `age-` tags.
- Only the tags you list are read. Jellyfin and Emby keep the keywords they download in the same list as
  your tags, so Curator never guesses which ones are yours.
- Empty by default, and it follows the preview / live setting like the rest of age groups.

### Use the Common Sense age Plex already has

For anyone on Plex who runs the free Simple rules, or age groups without a model.

Plex's own movie and series agents keep the Common Sense Media age for many titles (the youngest age a title
suits). Curator doesn't read it today, so Simple rules see only the rating and the genres.

The plan is to read that age when a title has one:

- Simple rules and age groups use it ahead of the rating, so a G-rated film Common Sense puts at 8+ stays
  out of the age-4 group.
- With Claude or a model, it is one more fact sent with the title. Your rules and your own labels still win.
- Titles without one are judged as they are today. Jellyfin and Emby don't keep this age, so nothing
  changes there.

### Sort a title as soon as it is added

For anyone whose family requests titles and doesn't want a new kids film sitting in the main library until the
next night.

Today Curator sorts new titles in its nightly run.

The plan is a webhook address on Curator's page that Radarr and Sonarr call when they add a title (Settings,
Connect, Webhook):

- Curator decides that one title straight away and moves it if it is for kids, with the same rules, preview
  setting, caps and budget as the nightly run.
- The address has its own secret, and a call without it is refused. It only names a title; Curator looks up
  the facts itself.
- Off until you set it up. The nightly run stays and catches anything a call missed.

### What Curator found, after the first run

For anyone deciding whether Curator is worth keeping.

Today the first preview run lists each change it would make, one title at a time.

The plan is a short count at the top of the page and in the weekly email after the first run: how many kids
titles sit in the main library, how many grown-up titles sit in the Kids library, and how many titles with a
family rating it flagged, with the reason for each (a scary scene, a sad death). Nothing is changed by it; it
reads what the preview already found.
