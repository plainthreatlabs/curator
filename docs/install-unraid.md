# Install on Unraid

Read [Before you start](before-you-start.md) first.

Curator is not in Community Applications yet, so add its template by hand. It takes one command.

## 1. Add the template

Open the Unraid terminal (the `>_` icon at the top right) and run:

```sh
wget -O /boot/config/plugins/dockerMan/templates-user/my-curator.xml https://raw.githubusercontent.com/plainthreatlabs/curator/main/unraid/curator.xml
```

## 2. Create the container

1. Go to the **Docker** tab and click **Add Container**.
2. In the **Template** list at the top, choose **curator**.
3. Set **Time zone** to yours, for example `Europe/London`. Leave the rest as it is.
4. Click **Apply**. Unraid downloads Curator and starts it.

## 3. Get the setup code

On the **Docker** tab, click Curator's icon and choose **Logs**. Near the end is a line like
`setup code: a1b2-c3d4`. The code is new every time Curator starts.

Or in the Unraid terminal (the `>_` icon at the top right): `docker logs curator`.

## 4. Open the setup page

Click Curator's icon and choose **WebUI** (or open `http://<your Unraid address>:8080`), enter the code and
follow the steps ([shown here with pictures](setup-page.md)). For your media server, Radarr and Sonarr, give the address you use in a browser, such as
`http://192.0.2.10:32400`, not `localhost`.

On the **Options** step, set a page password: on Unraid the page is reachable from your whole home network.

Saving restarts Curator in preview mode.

## 5. Try it

Open **Tools** in the ☰ menu at the top right of Curator's page and press **Run now**; the log shows on the same page.

Or click Curator's icon, choose **Console** and run:

```sh
python curator.py --once
```

This is a preview run: nothing is sent to Claude and nothing changes on your server. The log says how many
titles it would decide and which moves it would make. When it looks right, go on to
[Going live](going-live.md), then [Using each feature](features.md).

## Updating

When a new version is out, Curator's page shows a banner, and its **Updates** page has the release notes
and these same steps.

On the **Docker** tab click **Check for Updates** at the bottom. When Curator shows **apply update**, click
it. Your answers and decisions are kept.

## Where things are kept

Curator's answers and decisions are in `/mnt/user/appdata/curator/data`, with the rules you write on its
**Family rules** page (see [Family rules](../README.md#family-rules)). `/mnt/user/appdata/curator/config` is for
files of your own that Curator only reads: a rules file from before 1.8, or a certificate file.

If the setup page says the data folder isn't writable, run this in the Unraid terminal and reload the page:

```sh
chown -R 99:100 /mnt/user/appdata/curator
```
