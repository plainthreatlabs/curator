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
| Gitleaks | Keys, tokens and passwords, in the whole history |
| Timeouts | A network call without a timeout |
| Compose | The example Compose file losing `no-new-privileges`, `cap_drop` or its memory limit, or an unpinned image (reviewed exceptions, with reasons, in `.composecheck`) |

A release image is published only after the tests pass on the tagged commit (`.github/workflows/release.yml`).

## What is built in

- The container runs as a non-root user (uid 911). The example Compose file drops all capabilities, sets
  `no-new-privileges`, makes the root filesystem read-only and publishes the page on localhost only.
- The base image, the Python packages and the GitHub Actions are pinned to exact versions.

## What is not covered

Curator is a small project and has had no outside security audit. The published image is not scanned for
known vulnerabilities in its packages.
