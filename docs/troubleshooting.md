# Troubleshooting

The setup page tests every address and key when you press Continue and says what is wrong. This page
explains those messages and a few problems from outside the setup page.

## The setup page

### I can't find the setup code

It is in Curator's log, on a line like `setup code: a1b2-c3d4`. Where to read the log:

- **A terminal on the machine where Docker runs** (on another machine, connect over SSH first): run
  `docker logs curator` from any folder. `docker compose logs curator` shows the same, but only works
  inside the folder that holds your `compose.yaml`.
- **Docker Desktop:** **Containers**, click **curator**, the **Logs** tab.
- **Unraid:** the **Docker** tab, click Curator's icon, **Logs**.
- **A NAS or Portainer:** the `curator` container in the container app, then **Logs** (or **Log**).

The command is run on the Docker machine itself, not inside the Curator container and not on the computer
you browse from (unless that is the same one). The code changes every time Curator starts, so read it again
after a restart.

### The page doesn't open

- Check the container is running.
- With the example Compose file the page answers on the Docker machine only, at `http://localhost:8080`.
  From another device, see step 3 of the [Linux guide](install-linux.md), or step 5 of the
  [Docker Desktop guide](install-docker-desktop.md) on Windows or Mac.
- If something else uses port 8080, change the first number on the `ports` line and use that port.

### "Couldn't reach" the address

Curator runs in a container, and inside a container `localhost` and `127.0.0.1` mean the container itself.
Give each server's address on your network, such as `http://192.0.2.10:32400`.

On Docker Desktop (Windows or Mac), a server on the same computer is `http://host.docker.internal:<port>`.

If the address is right, check the port (Plex 32400, Jellyfin and Emby 8096, Radarr 7878, Sonarr 8989,
Tautulli 8181) and that it starts with `http://`, or `https://` if that is how you open it.

### "Curator doesn't trust its certificate"

The address starts with `https://` and the server answered, but its certificate isn't one Curator can
check. The words in brackets say why.

- **Plex with an IP address** (`https://192.0.2.10:32400`, "IP address mismatch"): Plex's own certificate
  is made only for its `plex.direct` name, so no IP address or name of yours matches it. On your home
  network, start the address with `http://` instead (`http://192.0.2.10:32400`); Plex answers on both.
- **"self-signed certificate"** or **"unable to get local issuer certificate"**: the certificate was made
  by you or by a certificate authority of your own. Give Curator the certificate (or your authority's
  certificate) as a file in PEM format, the kind that starts with `-----BEGIN CERTIFICATE-----`:

  1. Put the file in Curator's `config` folder, for example `config/my-ca.pem`. It has to be readable by
     the user Curator runs as (uid 911; 99 on Unraid).
  2. Add the setting `CA_FILE` with the file's path inside the container, `/config/my-ca.pem`.
     [Changing a setting](features.md#changing-a-setting) shows where settings go on your install.
  3. Restart Curator and press the button on the setup page again.

  Curator then trusts that certificate as well as the usual public ones. If the file can't be read,
  Curator stops at start and its log says why.
- **"certificate is not valid for ..."** or **"Hostname mismatch"**: the certificate was made for another
  name than the one in the address. Use the name the certificate was made for, not the IP address.
- **"certificate has expired"**: renew it on the server.

There is no setting that turns the check off. If none of this is possible and the server is on your own
network, use its `http://` address instead.

### "Couldn't make a secure connection"

The address starts with `https://`, but the server doesn't speak HTTPS on that port. Start the address with
`http://`, or use the port your server's HTTPS runs on.

### "...answered but refused the key"

The address is right and the key is not. Copy it again, all of it, with no space at either end. For Plex
it is the token, not your Plex password. See [Before you start](before-you-start.md) for where each key is.

### "Something answered, but it doesn't look like..."

The address points at a different program, usually because of the port. Check it against the list above.

### "...has no libraries yet" or "has no root folder yet"

Add your libraries on the media server, or your library folder in Radarr or Sonarr (**Settings**, **Media
Management**), then press Continue again.

### "Each of the four has to be a different library"

Curator needs two libraries for movies and two for TV. Make the kids libraries first; see
[Before you start](before-you-start.md).

### "Anthropic refused that API key"

Copy the key again from the Anthropic Console. A key is shown in full only when it is created, so if you
no longer have it, create a new one. You can also leave the key empty and add it later.

### "Curator's data folder isn't writable"

On Linux, run `sudo chown 911:911 data` in the folder with `compose.yaml`. On Unraid, run
`chown -R 99:100 /mnt/user/appdata/curator` in the Unraid terminal. On a NAS whose Compose file has a
`user:` line, give the folder to those numbers. Then reload the page.

## After setup

### Nothing happens

Curator starts in preview and changes nothing until you turn it on; see [Going live](going-live.md). The
log says `mode=preview` or `mode=live` on its last line at start.

### Titles are labelled but don't move

Look in the log after a run:

- `would move to Kids Movies: Title` means `MOVES` is still on preview. See [Going live](going-live.md).
- `not in Radarr, can't be moved` (or Sonarr) lists titles Radarr or Sonarr don't have. Curator only moves
  through them, so add the title there or move its folder yourself.
- `move limit of 20 reached` means the rest wait for the next night. `MAX_MOVES_PER_RUN` raises the limit.
- `skipped move, folder is outside the ... roots` means the title's folder is not directly inside the main
  or the kids folder you gave on the Folders step.
- `in Kids Movies but judged not for kids, so they stay and wait for you on the page` lists titles in a Kids
  folder that Curator doubts. It never takes one out by itself unless it has an adult rating: press **Keep in
  Kids** or **Take out** for each on the Review page.

### The run stopped early

The last line of a run says why: `nightly limit of 600 titles reached` (the rest are sent the next night) or
`monthly budget of $1.00 reached` (asking starts again next month, or when you raise **Monthly budget** on
the Who decides step).

### The weekly email doesn't arrive

It is only sent when `MODE` is live and the email settings are set. Send a test and read what it answers;
see [The weekly email](features.md#the-weekly-email).

### The Most Watched collections are missing

They need Plex, Tautulli and `MODE` on live. The log says `Most Watched skipped` with the reason when one
is missing. See [Most Watched collections](features.md#most-watched-collections).

### The Age groups page is empty, or a child sees nothing

The page fills in after a run with `MODE` on live. A child restricted to age labels sees nothing until
**Age group labels** is on Live and a run has written them. See [Age groups](age-groups.md).

### I want to change an answer

Use **Settings** in the ☰ menu at the top right of Curator's page. To start over, delete `settings.json` from the data
folder and restart Curator.

### Curator's page asks for a code

Without a page password, Curator's pages and Settings are protected by a page code. Curator prints it to its
log when the code page is opened (the line starting `page code:`; open the page first, then read the log in
the same place as [the setup code](#i-cant-find-the-setup-code)) and makes a new one each time it starts (the browser that saved the setup stays signed in through the restart
right after). Setting a page password on the Options step replaces it with a login (user
`curator`). After a wrong code, wait a moment before the next try.

### "Curator doesn't answer to this name"

You opened the page by a name Curator doesn't expect, such as your own domain. Open it by the server's IP
address, or set `PAGE_URL` (or `PAGE_HOSTS`) to the name you use and restart Curator. See
[The Review page](../README.md#the-review-page).

### Kids titles show in both libraries (Plex)

The main library isn't ignoring `_Kids`. Check the `.plexignore` files and the partial-scan setting in the
README under [Folder layout](../README.md#plex).

### A child's account still shows titles from the main library

Curator sorts titles into the kids libraries; which libraries an account may open is set on the media
server. See [A child's account](child-accounts.md).

### A title went to the wrong side

Find it with **Find a title** at the top of Curator's page and press **For kids** or **Not for kids**, or label it
yourself on the media server (`kids` or `not-kids` on Plex; `curator-kids` or `curator-not-kids` tags on
Jellyfin and Emby). A button on the page moves it at once (when moves are live); a label on the server is
followed that night. Either way Curator learns from it for similar titles.
[Your own labels](features.md#your-own-labels) shows where to click.

### The Updates page says it couldn't reach GitHub

The daily update check needs the container to reach `api.github.com` over HTTPS. A firewall or a network
without internet access stops it; Curator works as before, and only the update check is missing. It tries
again after six hours, or press **Check now** once the network is back. To stop it trying, press **Stop
checking by itself** on the Updates page, or set `UPDATE_CHECK=off`
([Changing a setting](features.md#changing-a-setting)). "GitHub refused for now (too many requests from this
address)" means many devices behind the same address asked GitHub lately; it goes away by itself.

## Still stuck

Open an issue at <https://github.com/plainthreatlabs/curator/issues> with the last 50 lines of the log.
Curator never writes keys to its log, but check before you paste.
