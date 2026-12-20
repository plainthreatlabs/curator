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

Since 1.7.0 the Review page counts what the last run looked at: how many titles are for kids, how many are
not, how many it would move, and how many wait for you.

Since 1.8.0 the Family rules page lists the titles with a kids rating that your rules kept out, with the reason
for each (a scary scene, a sad death).

The plan is the same counts in the weekly email after the first run. Nothing is changed by it; it reads what
the run already found.

### Check what each child's account can see

For anyone who has set up a child's account and wants to know it really holds only what it should.

Today Curator sorts and labels titles, and the server's own restrictions decide what each account sees. Those
restrictions can let titles through (unrated titles, rows like Up Next, a label set up the wrong way), and the
only way to find out is to sign in as the child and look.

The plan is a check, per child's account, that lists titles the account can open which Curator has judged not
for kids, or too old for that child's age group:

- It only reads; it changes nothing on the server.
- The list is on Curator's page. The weekly email gives a count and a link, not titles.
- Off until you name the accounts to check.

### Move a child up an age group on their birthday

For anyone using [age groups](docs/age-groups.md) whose children keep growing.

Today you let each child's account see the age labels up to their age, and change it by hand as they get
older.

The plan is a setting with each child's account and their birth month and year. Curator works out the age
group and, in the month of the birthday, lets that account see the next group's titles:

- Only the month and year are kept, not the full date.
- It starts in preview and lists the change it would make, like the rest of age groups.
- It only ever widens an account to the group its age allows; it never opens the whole library.

### Labels for what worries you

For anyone who wants to keep one kind of scene (scary, a sad death, rude language) from one child but not
another.

Today a kids title gets a kids label and, with age groups, an age label.

The plan is a label for each worry your rules name, added to the kids titles that have it, so you can block
that label on one child's account:

- You choose the worries in your rules; Curator adds no others.
- Most useful on Jellyfin and Emby, which can block a tag. Plex can only allow labels, so there the labels
  help you find titles rather than hide them.
- One command removes them again, like the age labels.

### Check what a child asks for

For anyone whose children request titles in Overseerr, Jellyseerr or Seerr.

Today a request from a child's account waits for you like any other, and Curator only sees the title once it
is in the library.

The plan is that Curator looks at each request from a child's account as it comes in, with your rules and that
child's age group:

- A title that isn't for that child is declined, with the reason, so the child knows why.
- Curator never approves a request. Anything it doesn't decline waits for you as it does today.
- You name the children's accounts; requests from other accounts are left alone. It starts in preview,
  listing what it would decline.
