# A child's account: only the kids libraries

Curator sorts your titles into the kids libraries. It does not decide who can open which library: that is
set on your media server, once per child. Until it is, a child's account still shows everything.

The safest setting is the simplest one: let the child's account open **only the kids libraries**. An account
that can't open the main libraries has nothing from them to show, on the home screen or anywhere else.

A rating limit on its own is weaker. A title with no rating, or with the wrong one, can slip past it, and
people have reported restricted titles turning up in rows such as Up Next and Recently Added. Use a rating
limit as a second check if you like, not as the only one.

The menu names below can differ a little between server versions.

## Plex

1. Settings, then **Manage Library Access** (called Users & Sharing in older versions).
2. Add the child as a managed user, or choose them if they are there already.
3. Under the libraries, tick only **Kids Movies** and **Kids TV**. Save.

With Plex Pass, the **Restrictions** tab adds limits by rating and by label. They are not needed for this;
[Age groups](age-groups.md#plex) uses the labels to give each child a different set of titles.

## Jellyfin

1. Dashboard, **Users**, choose the child (or add them).
2. On the **Profile** tab, make sure **Allow this user to manage the server** is off.
3. On the **Access** tab, turn off **Enable access to all libraries** and tick only the two kids libraries.
4. On the **Parental Control** tab, under **Block items with no or unrecognized rating information**, tick
   Movies and Shows if you also set a maximum rating there. Without that tick, unrated titles pass the limit.
5. Save.

Jellyfin's own guide: [Managing users](https://jellyfin.org/docs/general/server/users/adding-managing-users).

## Emby

1. Settings, **Users**, choose the child (or add them).
2. On the **Access** tab, turn off **Enable access to all libraries** and tick only the two kids libraries.
3. On the **Parental Control** tab, if you set a maximum rating, also block items with no or unrecognized
   rating information.
4. Save.

Emby's own guide: [Parental Controls](https://emby.media/support/articles/Parental-Controls.html).

## Check it

Sign in as the child and look at the home screen, the search and the rows of recent and next titles. A
title from a main library should not be anywhere. Do this again after adding a new library: on some servers
a new library is open to every account until you say otherwise.

## A different set of titles for each child

One kids library is the same list for every child. [Age groups](age-groups.md) labels each kids title for
the youngest age it suits, and you then limit each child's account to the labels for their age.
