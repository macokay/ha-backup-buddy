# Backup Buddy

<img src="backup_buddy/icon.png" width="96" alt="">

A Home Assistant add-on for swapping encrypted backups with a friend over Tailscale.
Offsite backup without a cloud service, and without opening your network to each other.

- Login by link, no keys to copy
- Send, receive, or both
- Status page with the addresses to type in, what is stored, download and delete
- Size limit, so a friend cannot fill your disk
- Danish and English

## How it stays closed

The add-on runs its own Tailscale node in userspace mode. It does not use host networking, publishes no
ports and maps none of your folders. From the other side only the backup port answers, behind a
password. If you only send, the node refuses all inbound connections.

A security hole in Tailscale, rclone or socat could still give code execution inside the container,
which has ordinary network access from your Home Assistant.

## Install

1. **Settings > Add-ons > Add-on store > ⋮ > Repositories**, add `https://github.com/macokay/ha-backup-buddy`.
2. Install **Backup Buddy**, then follow its **Documentation** tab ([same text](backup_buddy/DOCS.md)).

Needs Home Assistant OS or Supervised, and a Tailscale account.

## License

[MIT](LICENSE)
