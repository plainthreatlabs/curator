# Install on Synology, QNAP, TrueNAS or Portainer

Read [Before you start](before-you-start.md) first.

These all work the same way: you paste a short Compose file into the NAS's container app and start it.
The file below keeps Curator's data in a Docker volume, so there are no folder permissions to set.

```yaml
services:
  curator:
    image: ghcr.io/plainthreatlabs/curator:latest
    container_name: curator
    environment:
      TZ: Etc/UTC              # your time zone, e.g. Europe/London
      # MODE: live             # see docs/going-live.md
      # MOVES: live
    volumes:
      - curator-data:/data
    ports:
      - "8080:8080"            # on QNAP, 8080 is the NAS's own page: use "8081:8080"
    mem_limit: 768m
    security_opt: [no-new-privileges]
    cap_drop: [ALL]
    restart: unless-stopped

volumes:
  curator-data:
```

If port 8080 is already used on your NAS, change the first number, for example `"8081:8080"`, and use that
port in the addresses below. On QNAP, 8080 is the NAS's own admin page, so use another port there.

## Where to paste it

- **Synology (Container Manager, DSM 7.2 or newer):** **Project**, **Create**. Give it the name `curator`, pick any folder,
  choose **Create docker-compose.yml**, paste the file and finish the wizard.
- **TrueNAS (24.10 or newer):** **Apps**, **Discover Apps**, the menu at the top right, **Install via
  YAML**. Name it `curator` and paste the file.
- **Portainer:** **Stacks**, **Add stack**. Name it `curator`, paste the file into the web editor,
  **Deploy the stack**.
- **QNAP (Container Station):** **Applications**, **Create**. Name it `curator`, paste the file, **Create**.

## Get the setup code

In the same app, open the list of containers, click the `curator` container and open its **Logs** (or
**Log**). Near the end is a line like `setup code: a1b2-c3d4`. The code is new every time Curator starts.

If you would rather use a terminal: connect to the NAS over SSH and run `docker logs curator` (some NAS
systems need `sudo` in front).

## Open the setup page

Go to `http://<your NAS address>:8080`, enter the code and follow the steps ([shown here with pictures](setup-page.md)). For your media server, Radarr
and Sonarr, give the address you use in a browser, such as `http://192.0.2.10:32400`, not `localhost`.

Open the page by the NAS's IP address or by a home name such as `nas` or `nas.local`. A full domain name,
such as `nas.example.com`, is refused with "Curator doesn't answer to this name", so that a web page
elsewhere can't reach Curator through your browser. To use such a name, add `PAGE_HOSTS: nas.example.com`
under `environment:` in the Compose file, lined up with `TZ`, and redeploy the project.

On the **Options** step, set a page password: the page is reachable from your whole home network.

Saving restarts Curator in preview mode.

## Try it

Open **Tools** at the top of Curator's page and press **Run now**; the log shows on the same page.

Or open a terminal (or **Console**, **Exec**) on the `curator` container from the same app and run:

```sh
python curator.py --once
```

This is a preview run: nothing is sent to Claude and nothing changes on your server. The log says how many
titles it would decide and which moves it would make. When it looks right, go on to
[Going live](going-live.md), then [Using each feature](features.md).

## Updating

When a new version is out, Curator's page shows a banner, and its **Updates** page has the release notes
and these same steps.

In the same app, download the newest `ghcr.io/plainthreatlabs/curator:latest` image and recreate the
container. In Portainer: open the stack, **Editor**, **Update the stack**, with **Re-pull image and
redeploy** turned on. The other apps have a similar action on the project or app. Your answers and
decisions are in the data volume (its name ends in `curator-data`) and are kept.

## Your family's rules

With this file Curator uses its built-in rules. To use your own `policy.txt`, first make a folder for it on
the NAS (for example `/volume1/docker/curator/config`) and put `policy.txt` in it. Then, in the Compose
file, add a line under the first `volumes:`, below `- curator-data:/data`, that maps that folder to
`/config`: `- /volume1/docker/curator/config:/config:ro`. Redeploy. See [Your rules](../README.md#your-rules).

The rules file is only used with Claude or a model; Simple (the rules on the setup page) ignores it.
