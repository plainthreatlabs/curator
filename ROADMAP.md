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
