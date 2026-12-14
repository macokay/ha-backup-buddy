# Backup Buddy

Two friends each keep the other's encrypted Home Assistant backup offsite.

## Set up

Both of you install the add-on. Pick one Tailscale network for the two add-ons: one of yours, or a
new free one used only for this.

1. **Configuration:** set a *password for your friend*. Start the add-on.
2. **Open Web UI:** click the login link and approve the device in the chosen network.
   In the Tailscale admin console, turn **key expiry off** for the device.
3. The page now shows **your address**. Give it, and your password, to your friend.
4. Put your friend's address in **Send to** and restart.
5. The page now shows a URL. Add the **WebDAV** integration with that URL, user `backup` and your
   **friend's** password.
6. **Settings > System > Backups:** choose the WebDAV location and turn **encryption** on.
   Save your encryption key somewhere else than the places your backups go.

Only one direction wanted? The receiver turns on *Receive backups*. The sender turns it off and only
fills in *Send to*; its Tailscale node then refuses every inbound connection.

## Access rules

With the default Tailscale rules everything in the network can reach everything else. To limit it, tag
the devices and allow only port 8080:

```json
"tagOwners": { "tag:backup": ["autogroup:admin"] },
"grants": [ { "src": ["tag:backup"], "dst": ["tag:backup"], "ip": ["tcp:8080"] } ]
```

Remove or narrow any wider rule, or this one changes nothing.

## Restore

Your own Home Assistant lists the remote backups under **Settings > System > Backups**. If it is gone,
your friend downloads the file from the add-on's page and sends it to you. You need your encryption key.

## Good to know

- Your friend **can delete** your backups but cannot read them without your key.
  Keep at least one more copy somewhere else.
- Uninstalling the add-on deletes what it stores for your friend.
- The stored files are left out of your own Home Assistant backups.
