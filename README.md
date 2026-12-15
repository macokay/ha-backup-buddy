# Backup Buddy

<img src="backup_buddy/icon.png" width="96" alt="">

A Home Assistant add-on and integration for swapping encrypted backups with a friend over Tailscale.
Offsite backup without a cloud service, and without opening your network to each other.

- Set up on one page: send, receive, or both
- One invitation code instead of addresses and passwords
- Discovered by Home Assistant, shown as its own backup location
- Size limit, so a friend cannot fill your disk
- Danish and English

## How it stays closed

**If you receive, you must restrict your Tailscale access rules.** A new Tailscale network lets every device
reach everything, including your friend's. See the [access rules](backup_buddy/DOCS.md#access-rules-only-if-you-receive).

With those rules in place:

You receive in your own Tailscale network and send into your friend's, each through a separate node in
userspace mode. The add-on does not use host networking, publishes no ports and maps none of your
folders. Only the backup port of the receiving node answers, behind a password. The sending node refuses
all inbound connections.

A security hole in Tailscale, rclone or socat could still give code execution inside the container,
which has ordinary network access from your Home Assistant.

## Install

1. In the Marketplace (HACS), add `https://github.com/macokay/ha-backup-buddy` as a custom repository of the
   type **Integration**, download **Backup Buddy** and restart Home Assistant.
2. Under **Settings > Apps > App store > ⋮ > Repositories** (formerly Add-ons), add the same address.
3. Install the **Backup Buddy** add-on, then follow its **Documentation** tab ([same text](backup_buddy/DOCS.md)).

Needs Home Assistant 2026.11 or newer, on Home Assistant OS or Supervised.
A Tailscale account is only needed to receive.

## Entities

| Entity | When | What it tells |
|---|---|---|
| Buddy online | You send | Your friend's storage answers |
| Receiving paused | You receive | The size limit is reached |
| Last backup from buddy | You receive | When your friend's newest backup arrived |
| Stored for buddy | You receive, off by default | How much your friend's backups take up |

Names are in English or Danish; change it under the integration's **Reconfigure**.

## Status

Early. It runs in both directions between two homes on amd64. **Restoring from a friend has not been tested
yet**, neither has aarch64, or running send-only and receive-only on live systems. Keep another copy.

## License

[MIT](LICENSE)
