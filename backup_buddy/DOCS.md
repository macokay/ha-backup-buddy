# Backup Buddy

Two friends each keep the other's encrypted Home Assistant backup offsite, over Tailscale.

Two parts work together: this **add-on** (the connection and the storage) and the **Backup Buddy
integration** (the backup location in Home Assistant). Install the integration first. The page of this
add-on, opened with **Open Web UI**, leads you through the rest and explains each step.

Full guides with screenshots are on GitHub:

- [Setup guide](https://github.com/macokay/ha-backup-buddy/blob/main/docs/setup.md)
- [Tailscale guide](https://github.com/macokay/ha-backup-buddy/blob/main/docs/tailscale.md)
- [How it works](https://github.com/macokay/ha-backup-buddy/blob/main/docs/how-it-works.md)
- [Restore](https://github.com/macokay/ha-backup-buddy/blob/main/docs/restore.md)
- [Troubleshooting](https://github.com/macokay/ha-backup-buddy/blob/main/docs/troubleshooting.md)

## Set up

Choose what you want on the page:

| Choice | What happens | Tailscale account | You exchange |
|---|---|---|---|
| Only send | Your backup is stored at your friend's | Not needed | Your friend sends you a code |
| Only receive | Your friend's backup is stored here | Needed | You send your friend a code |
| Both ways | You keep each other's backup | Needed | You each send a code |

### If you receive

1. **Restrict your Tailscale access rules first**, see below. Do not skip it: without it your friend's device
   can reach your whole network.
2. In the Tailscale admin console, create an auth key under **Settings → Keys**: one use, not ephemeral, with
   the tag `tag:backup-sender`.
3. On the page, put your name and the key, and save.
4. After the restart, open the login link on the page and approve the device in your network.
5. When **Your code** appears, send it to your friend **privately**. It holds a password and a key.

### If you send

Paste your friend's code on the page and save. You need no Tailscale account.

### Then

Home Assistant shows **Backup Buddy** as discovered under **Settings → Devices & services**. Add it, there is
nothing to fill in. If you send, turn it on under **Settings → System → Backups** with **encryption**, and
save your encryption key somewhere other than where your backups go.

## Access rules (only if you receive)

Your friend's sending device sits **in your network**. A new Tailscale network has a rule that lets every
device reach everything, so your friend's device could reach all of yours.

**Delete the rule that has `"*"` as its source** (`src`, in `grants` or `acls`), and use these:

```json
"tagOwners": {
  "tag:backup-inbox": ["autogroup:admin"],
  "tag:backup-sender": ["autogroup:admin"]
},
"grants": [
  { "src": ["autogroup:member"], "dst": ["*"], "ip": ["*"] },
  { "src": ["tag:backup-sender"], "dst": ["tag:backup-inbox"], "ip": ["tcp:8080"] }
]
```

The first grant keeps full access for your own devices. Tagged devices, such as your friend's, only get what
is listed. If you have other tagged devices that need access, give them their own rule.

## Restore

Your own Home Assistant lists the remote backups under **Settings → System → Backups**. If it is gone, your
friend downloads the file from the add-on's page and sends it to you. You need your encryption key. See
[Restore](https://github.com/macokay/ha-backup-buddy/blob/main/docs/restore.md).

## Good to know

- Your friend **can delete** your backups but cannot read them without your key. Keep at least one more copy
  somewhere else.
- Uninstalling the add-on deletes what it stores for your friend.
- The stored files are left out of your own Home Assistant backups.
