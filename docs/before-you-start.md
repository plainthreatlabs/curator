# Before you start

Ten minutes of preparation makes the setup page quick. You need the first three things; the rest are
optional and can be added later from the Settings link.

## 1. Two kids libraries on your media server

Curator sorts titles between four libraries: your movies, your kids movies, your TV shows and your kids TV.
If you don't have the two kids libraries yet, make them first. They can start empty.

- **Jellyfin and Emby:** make a `Kids Movies` folder beside your `Movies` folder and a `Kids TV` folder
  beside your `TV Shows` folder, on the same disk. Add each as its own library.
- **Plex:** make a `_Kids` folder inside your `Movies` folder and another inside `TV Shows`, and add each as
  its own library. Plex needs one more step so the main library ignores `_Kids`; it is in the README under
  [Folder layout](../README.md#plex).

## 2. Your media server's address and key

The address is what you type in a browser to open the server from another device, such as
`http://192.0.2.10:32400` for Plex or `http://192.0.2.10:8096` for Jellyfin and Emby. Use the machine's
network address, not `localhost` (see [Troubleshooting](troubleshooting.md#couldnt-reach-the-address) for
why).

Then the key that lets Curator in:

- **Plex token:** you can skip this one: on the setup page, **Sign in with Plex instead** signs Curator in on
  Plex's own page. To find the token yourself: in Plex Web, open any movie, click the `...` menu, choose
  **Get Info**, then **View XML**. A new tab opens. The token is the last part of that tab's address, after
  `X-Plex-Token=`.
- **Jellyfin API key:** **Dashboard**, then **API Keys**, then the plus button. Name it `Curator`.
- **Emby API key:** **Settings**, then **API Keys**, then **New API Key**. Name it `Curator`.

Treat the token or key like a password.

## 3. A way to run it

Pick the guide for the machine that will run Curator. It doesn't have to be the machine your media server
is on, only on the same network.

- [Windows or Mac (Docker Desktop)](install-docker-desktop.md)
- [Unraid](install-unraid.md)
- [Synology, QNAP, TrueNAS or Portainer](install-nas.md)
- [Linux with Docker Compose](install-linux.md)

## Optional

- **Something to make the decisions.** Curator runs in preview without it: it shows what it would do and
  changes nothing. There are three choices, and the setup page asks which you want:
  - *Simple* is free and needs nothing, and it is where the setup page starts: ratings and genres decide,
    and you sort the in-between titles.
  - *A free AI service* (Google Gemini, Groq or OpenRouter) needs only a key from that service's site; the
    setup page links to it. *A model of your own* is free if you already run Ollama or LM Studio. Have its
    address and the model's name ready.
  - *Claude* gives the best judgement and writes parent tips. It needs an Anthropic API key from the
    [Anthropic Console](https://console.anthropic.com/) (**API keys**, then **Create key**). Make a key
    just for Curator and set a spend limit there. Curator also keeps to its own monthly budget, $1.00
    unless you change it; a few thousand titles usually cost well under that.
- **Radarr and Sonarr addresses and API keys** (in each app: **Settings**, then **General**). With them,
  Curator moves titles between the main and kids folders. Without them it only labels titles on the server.
- **A TMDb API key** (themoviedb.org: **Settings**, then **API**; the short v3 key). It adds keywords to what
  Claude is told about each title.
- **Tautulli's address and API key** (Plex only; **Settings**, then **Web Interface**), for the Most Watched
  collections.
