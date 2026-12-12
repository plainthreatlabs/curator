# Install on Linux with Docker Compose

Read [Before you start](before-you-start.md) first. You need Docker with the Compose plugin, version 2.24
or newer (`docker compose version`). If `docker` answers "permission denied", put `sudo` in front of each
`docker` command. To change a file, open it with `nano compose.yaml` (Ctrl-O saves, Ctrl-X leaves).

## 1. Make a folder and get the Compose file

```sh
mkdir curator && cd curator
curl -fsSLo compose.yaml https://raw.githubusercontent.com/plainthreatlabs/curator/main/compose.example.yaml
mkdir -p data config && sudo chown 911:911 data
```

Curator runs as user 911 inside the container, so the `data` folder has to belong to it.

## 2. Start it and get the setup code

```sh
docker compose up -d
docker compose logs curator
```

Run both on the machine where Docker runs (a terminal on it, or over SSH), inside the `curator` folder from
step 1: `docker compose` commands only work in the folder that holds `compose.yaml`. From any other folder,
`docker logs curator` shows the same log.

Near the end of the log is a line like `setup code: a1b2-c3d4`. The code is new at every start.

## 3. Open the setup page

On the Docker host itself, open <http://localhost:8080>.

The example Compose file publishes the page on `127.0.0.1` only. If the host has no browser, either tunnel
the port from your own computer (`ssh -L 8080:127.0.0.1:8080 that-machine`, then open
<http://localhost:8080>), or change the `ports` line to `"8080:8080"` and open
`http://<the host's address>:8080`. If you open it up, set a page password on the Options step.

Enter the code and follow the steps ([shown here with pictures](setup-page.md)). For addresses, use each server's address on your network; inside the
container, `localhost` is the container itself. Saving restarts Curator in preview mode.

## 4. Try it

Open **Tools** at the top of Curator's page and press **Run now**; the log shows on the same page.
Or from the terminal, where the run's output prints:

```sh
docker compose exec curator python curator.py --once
```

This is a preview run: nothing is sent to Claude and nothing changes on your server. With Claude or a
model, `data/preview.jsonl` holds exactly what would be sent; with Simple there is no such file. When it looks right, go on to [Going live](going-live.md), then
[Using each feature](features.md).

## Your family's rules

Curator starts with built-in rules. To write your own:

```sh
curl -fsSLo config/policy.txt https://raw.githubusercontent.com/plainthreatlabs/curator/main/policy.example.txt
```

Edit `config/policy.txt`, then run `docker compose restart curator`. See
[Your family's rules](features.md#your-familys-rules).

The rules file is only used with Claude or a model; Simple (the rules on the setup page) ignores it.

## One command, no Compose file

```sh
docker run -d --name curator --restart unless-stopped \
  -p 127.0.0.1:8080:8080 -v curator-data:/data \
  -e TZ=Etc/UTC ghcr.io/plainthreatlabs/curator:latest
docker logs curator
```

This keeps Curator's data in a Docker volume, which needs no `chown`.

## Updating

When a new version is out, Curator's page shows a banner, and its **Updates** page has the release notes
and these same steps.

```sh
docker compose pull && docker compose up -d
```
