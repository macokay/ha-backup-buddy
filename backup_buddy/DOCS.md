# Backup Buddy

Two friends each keep the other's encrypted Home Assistant backup offsite.

Two parts work together: this **add-on** (the connection and the storage) and the **Backup Buddy
integration** (the backup location in Home Assistant). Install the integration first, see the
[README](https://github.com/macokay/ha-backup-buddy#install).

## Set up

Start the add-on, open its **Web UI** and choose what you want:

| Choice | What happens | Tailscale account | You exchange |
|---|---|---|---|
| Only send | Your backup is stored at your friend's | Not needed | Your friend sends you a code |
| Only receive | Your friend's backup is stored here | Needed | You send your friend a code |
| Both ways | You keep each other's backup | Needed | You each send a code |

### If you receive

1. In your Tailscale admin console, add the access rule shown on the page (below) under **Access controls**.
2. Create an auth key under **Settings > Keys** with the tag `tag:backup-sender`, used once.
3. Put your name and the key on the page and save.
4. After the restart, open the login link and approve the device in your network.
5. Send **your code** to your friend. It holds a password and a key, so send it privately.

### If you send

Paste your friend's code on the page and save.

### Then

Home Assistant shows **Backup Buddy** as discovered under **Settings > Devices & services**. Add it;
there is nothing to fill in. If you send, turn it on under **Settings > System > Backups**, with
**encryption**, and save your encryption key somewhere other than where your backups go.

## Access rule

Your friend's sending device sits in your network, so limit what it can reach:

```json
"tagOwners": {
  "tag:backup-inbox": ["autogroup:admin"],
  "tag:backup-sender": ["autogroup:admin"]
},
"grants": [ { "src": ["tag:backup-sender"], "dst": ["tag:backup-inbox"], "ip": ["tcp:8080"] } ]
```

Check that no other rule gives tagged devices more, for example a rule with `"src": ["*"]`.

## Restore

Your own Home Assistant lists the remote backups under **Settings > System > Backups**. If it is gone,
your friend downloads the file from the add-on's page and sends it to you. You need your encryption key.

## Good to know

- Your friend **can delete** your backups but cannot read them without your key.
  Keep at least one more copy somewhere else.
- Uninstalling the add-on deletes what it stores for your friend.
- The stored files are left out of your own Home Assistant backups.
