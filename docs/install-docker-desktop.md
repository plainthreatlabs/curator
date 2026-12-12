# Install on Windows or Mac (Docker Desktop)

Read [Before you start](before-you-start.md) first. This takes about ten minutes.

## 1. Install Docker Desktop

Download it from [docker.com](https://www.docker.com/products/docker-desktop/) and install it:

- **Windows:** run the installer, accept the offer to use WSL 2, then start Docker Desktop.
- **Mac:** pick the download for your Mac's chip (Apple or Intel; **About This Mac** in the Apple menu shows
  which), open the downloaded file, drag **Docker** into **Applications**, then open Docker from Applications.

The first time it starts, accept the terms. A Mac then offers the recommended settings: choose them and enter
your Mac's password. You can skip signing in to a Docker account. Wait until Docker Desktop says the engine
is running.

The computer has to stay on (and Docker Desktop running) for Curator's nightly run. In Docker Desktop's
settings, turn on **Start Docker Desktop when you sign in**. If the computer is asleep at the run time,
the run starts within a minute or so of it waking.

## 2. Make a folder for Curator

Make a folder named `curator` in your own user folder (`C:\Users\<your name>` on Windows, your home folder
on a Mac), not in Documents, Desktop or another folder that OneDrive or iCloud keeps in sync: Curator saves
your keys in it, and a sync in progress can stop a save. Download
[`compose.example.yaml`](../compose.example.yaml) into it: the link opens the file on GitHub, where you
press **Download raw file** (the arrow at the top right of the file). Rename the file to `compose.yaml`.

Windows hides file endings by default. If the file is really named `compose.yaml.txt`, Docker won't find
it: in File Explorer choose **View**, **Show**, **File name extensions** and check.

## 3. Start Curator

Open a terminal in that folder:

- **Windows:** open the folder in File Explorer, click the address bar, type `powershell` and press Enter.
- **Mac:** open Terminal, type `cd ` (with the space), drag the folder onto the window and press Return.

Then run:

```
docker compose up -d
```

The first start downloads Curator, which takes a minute.

## 4. Get the setup code

In the same terminal window, still in the `curator` folder, run:

```
docker compose logs curator
```

Near the end is a line like `setup code: a1b2-c3d4`. The code is new every time Curator starts.

`docker compose` commands only work in the folder that holds `compose.yaml`. If you closed the terminal,
open one in that folder again as in step 3, or run this one from any folder:

```
docker logs curator
```

Without a terminal: in Docker Desktop, open **Containers**, click **curator** and look at the **Logs** tab.

## 5. Open the setup page

Go to <http://localhost:8080> in a browser on the same computer, enter the code and follow the steps ([shown here with pictures](setup-page.md)).

One thing differs on Docker Desktop: if your media server (or Radarr, Sonarr or Tautulli) runs **on this
same computer**, its address for Curator is `host.docker.internal` in place of `localhost`, for example
`http://host.docker.internal:32400` for Plex. A server on another machine keeps its normal network address.

The page opens on this computer only. To open it from a phone or another computer as well, set a page
password on the Options step, then change the `ports` line in `compose.yaml` to `"8080:8080"`, run
`docker compose up -d` and open `http://<this computer's address>:8080`. On Windows, if it still doesn't
open, allow Docker Desktop on private networks in **Windows Security**, **Firewall & network protection**,
**Allow an app through firewall**.

When you press **Save**, Curator restarts in preview mode.

## 6. Try it

Open **Tools** at the top of Curator's page and press **Run now**; the log shows on the same page.
Or from the terminal, where the run's output prints:

```
docker compose exec curator python curator.py --once
```

This is a preview run: nothing is sent to Claude and nothing changes on your server. The log says how many
titles it would decide and which moves it would make.

When that looks right, go on to [Going live](going-live.md), then [Using each feature](features.md).

## Your family's rules

Curator starts with built-in rules. To write your own, save
[`policy.example.txt`](../policy.example.txt) (**Download raw file** on GitHub, as in step 2) as `policy.txt` in the `config` folder beside `compose.yaml`
(Docker made that folder at the first start), edit it, and run `docker compose restart curator`. On
Windows, check as in step 2 that the file isn't really named `policy.txt.txt`. See
[Your family's rules](features.md#your-familys-rules).

The rules file is only used with Claude or a model; Simple (the rules on the setup page) ignores it.

## Updating

When a new version is out, Curator's page shows a banner, and its **Updates** page has the release notes
and these same steps.

Open a terminal in the `curator` folder as in step 3, then:

```
docker compose pull
docker compose up -d
```

Your answers and decisions are in the `data` folder beside `compose.yaml` and are kept.
