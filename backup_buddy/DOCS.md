# Backup Buddy

Two friends each keep the other's encrypted Home Assistant backup offsite.

## Set up

You each **receive in your own** Tailscale network and **send into your friend's**. A problem in one
network then stops one direction only.

Both of you do the following.

1. Add the access rule to your network (below).
2. In the Tailscale admin console, create an auth key with the tag `tag:backup-sender` (one use only)
   and give it to your friend.
3. **Configuration:** turn *Receive backups* on, set a *password for your friend*, and start.
4. **Open Web UI:** under *Receive*, click the login link and approve the device in your network.
   The page then shows **your address**. Give it, and your password, to your friend.
5. Put your friend's address in **Send to** and their key in **Send auth key**. Restart.
6. The page shows a URL under *Send*. Add the **WebDAV** integration with that URL, user `backup` and
   your **friend's** password.
7. **Settings > System > Backups:** choose the WebDAV location and turn **encryption** on.
   Save your encryption key somewhere else than the places your backups go.

Only one direction wanted? The receiver skips *Send to*. The sender turns *Receive backups* off.

## Access rules

Your friend's sending device sits in your network, so limit what it can reach:

```json
"tagOwners": {
  "tag:backup-inbox": ["autogroup:admin"],
  "tag:backup-sender": ["autogroup:admin"]
},
"grants": [ { "src": ["tag:backup-sender"], "dst": ["tag:backup-inbox"], "ip": ["tcp:8080"] } ]
```

Check that no other rule gives tagged devices more, for example a rule with `"src": ["*"]`.

**Use the auth key, not the login link, for your friend's sender.** The key fixes the tag. A device
approved without a tag gets the same access as you have.

## Restore

Your own Home Assistant lists the remote backups under **Settings > System > Backups**. If it is gone,
your friend downloads the file from the add-on's page and sends it to you. You need your encryption key.

## Good to know

- Your friend **can delete** your backups but cannot read them without your key.
  Keep at least one more copy somewhere else.
- Uninstalling the add-on deletes what it stores for your friend.
- The stored files are left out of your own Home Assistant backups.
