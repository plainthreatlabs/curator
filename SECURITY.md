# Security

Curator holds a media server key (Plex, Jellyfin or Emby) and Radarr/Sonarr API keys, and its decide page can change your library.

## Reporting a problem

Please report a vulnerability privately with GitHub's **Report a vulnerability** button on this repository's
Security tab, not in a public issue. You should get a reply within a week.

## Running it safely

- Keep `.env` out of version control and readable only by you (`chmod 600`).
- Do not expose the decide page to the internet. Bind it to localhost or your LAN and set `PAGE_PASSWORD`.
  Without a password the page asks for a code from Curator's log; it is never open.
- Give Curator an Anthropic API key of its own, with a spend limit set in the Anthropic console.
- Start with every switch on `preview` and read the log before going live.

## How the code is checked

Every push and pull request runs these checks in GitHub Actions (`.github/workflows/ci.yml`). All but the
tests also run on the developer's machine before each commit.

| Check | What it looks for |
|---|---|
| Tests | The unit tests and the demo, run inside the built image |
| Ruff | Syntax errors, undefined names, errors caught and dropped, and risky calls: shell commands, `eval`/`exec`, SQL built from strings, TLS checks switched off, unsafe XML, YAML or pickle; also wasted work, such as a list built only to take its first element (rules in `ruff.toml`) |
| ShellCheck | Mistakes in the shell script that reads the release notes (`.github/release-notes.sh`) |
| Gitleaks | Keys, tokens and passwords, in the whole history |
| Timeouts | A network call without a timeout |
| Compose | The example Compose file losing `no-new-privileges`, `cap_drop` or its memory limit, or an unpinned image (reviewed exceptions, with reasons, in `.composecheck`) |

A release image is published only after the tests pass on the tagged commit, and only when `CHANGELOG.md` has notes
for that version (`.github/workflows/release.yml`). The release page is then made from those notes.

## What is built in

- The container runs as a non-root user (uid 911). The example Compose file drops all capabilities, sets
  `no-new-privileges`, makes the root filesystem read-only and publishes the page on localhost only.
- Wrong page logins and wrong page codes are slowed down. A password saved on the setup page is kept in
  `settings.json` only as a salted hash; one saved as typed by a version before 1.1.1 is turned into a hash
  when Curator starts.
- Without a page password, the browser that saves the setup stays signed in through the restart that follows:
  its sign-in is left in `.page-handoff` in the data folder (readable only by Curator's user), taken once by
  the restarted Curator and deleted, and of no use after 10 minutes.
- The base image is pinned to an exact version tag (not a digest), the four Python packages Curator installs
  to exact versions (the packages they pull in are not pinned), and the GitHub Actions to commit hashes.

## What is not covered

Curator is a small project and has had no outside security audit. The published image is not scanned for
known vulnerabilities in its packages.
