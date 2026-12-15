# Restore

A backup at your friend's is only useful if you can get it back. This page says how, and what has been
tested.

> **Tested, 2026-12-15, on a fresh Home Assistant OS machine:** a backup was sent to a friend, downloaded from the
> friend's page, uploaded during the first setup of an empty Home Assistant, and restored with the encryption key.
> The old user, the settings and the Backup Buddy integration came back, and so did the Backup Buddy app, which then
> connected to the friend by itself. A wrong key was refused. Keep another copy of your backups elsewhere anyway.

## You still have a working Home Assistant

1. Go to **Settings → System → Backups**. Backups stored at your friend's are listed, with Backup Buddy as
   one of their locations.
2. Select the backup, choose **Restore**, and enter your encryption key.

Home Assistant fetches the file from your friend through the integration. It can take a while, since the
file travels over Tailscale. Your friend's Home Assistant has to be running.

## Your Home Assistant is gone

**Make sure the old machine is switched off first**, if there is a chance it still runs. A restored Backup Buddy
reuses its old Tailscale device, so two machines running it at the same time fight over that one device and both
lose the connection.

You have a new, empty Home Assistant, and no Backup Buddy yet. So Home Assistant cannot fetch the backup
itself.

1. **Ask your friend** to open their Backup Buddy page and download your backup under **Stored for your
   friend**. Pick the newest one, or an earlier one.
2. Have your friend send the file to you.
3. On your new Home Assistant, choose **Restore from backup** during setup (or **Settings → System →
   Backups → Upload backup**), upload the file and enter your **encryption key**.
4. **Tick the apps** in the list of what to restore, including Backup Buddy. Home Assistant only restores the apps
   you choose, and they are downloaded again, so the machine needs internet.

You need the encryption key. Without it nobody can open the backup, not even your friend. This is why the
key must not live in a place that depends on Home Assistant.

## After the restore

The backup includes the add-on and its settings, except the files stored for your friend. If Backup Buddy
does not connect afterwards:

- Open its page. If a device shows a login link or a message about an expired key, ask your friend for a new
  code and paste it.
- If your receiving device needs a login again, use the link on the page and approve it.
- If the old machine stayed on for a while, delete its Backup Buddy devices in the Tailscale admin console, restart
  the add-on, and approve the login again.

## Check your encryption key now

Before you need it: Home Assistant can show the key in the backup settings (**Settings → System → Backups**). Check that the
copy you saved is the same. Both of you should do this once.

## Restore your friend's backup

If your friend lost theirs, it works the same way in the other direction. You are the one who downloads the
file from **your** page, and you send it to your friend.
