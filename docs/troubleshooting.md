# Troubleshooting

Start with the add-on's page and the log of the add-on (**Settings → Apps → Backup Buddy → Log**). The log
never contains passwords or keys.

## Backup Buddy is not discovered

- The **integration** must be installed, and Home Assistant restarted afterwards. Discovery cannot happen
  before.
- The add-on must be **started** and set up on its page. It announces itself only once it has something to
  do (a code pasted, or receiving with a password).
- Look under **Settings → Devices & services** for a **Discovered** card. If you dismissed it, select
  **Add integration → Backup Buddy**; it finds the add-on again.

## The page says "Starting" and never connects

- **Receiving:** open the login link on the page and approve the device in your own Tailscale network.
- If there is no link, restart the add-on and look again after a minute.
- **Sending:** the key in your friend's code may be used or expired. Ask for a new code.

## "Your code" does not appear

The code needs two things: the receiving device is connected, and there is a **Tailscale key for your
friend** saved. Check both on the page.

## Backup Buddy is missing from the locations

The location only exists when you send. If you chose **Only receive**, there is none. Otherwise paste your
friend's code on the page, select **Save and restart**, and wait a minute.

## The backup fails for Backup Buddy only

The message under the backup tells you which of these it is:

| Message | Cause | What to do |
|---|---|---|
| Friend refused the password | The password in your code changed, or your friend reinstalled | Ask for a new code and paste it |
| Could not reach your friend, or there is no room: your friend has no room left | Your friend's disk limit is reached | Ask your friend to delete old backups on their page or raise the limit. Your Home Assistant's own retention also frees room |
| Could not reach your friend, or there is no room | Your friend's Home Assistant is off, or their Tailscale is down | Ask your friend to look at their page |
| This backup is not encrypted, so it was not sent | The backup was made without encryption | Turn on encryption for your backups under **Settings → System → Backups**, or leave Backup Buddy out of that one backup |
| ...only N of M bytes arrived | The line broke during the upload | Try again. The half file was deleted by itself |

The sensors tell the same story: **Buddy online** is off when your friend does not answer, and **Full** is
on when you have no room left for your friend.

If the add-on itself stops, for example because Tailscale crashed inside it, turn on **Watchdog** on the
add-on's Info page. Home Assistant then starts it again.

## Two Backup Buddy apps in the app store

You may have installed an early version from a local folder. Keep the one from the repository, and remove the
other. Its settings and Tailscale devices are separate.

## My friend's backup is not here, but they say it was sent

- On your page, check **Stored for your friend**. Only complete backups are listed.
- Check the sensor **Full** and the size limit. When you are full, nothing new is accepted, but your friend can still delete.
- Your receiving device must be **Connected** when they send.

## Tailscale says the device is not allowed to use the tag

The tag has to exist under `tagOwners` in your policy before a device or a key can use it. Add the rules from
[the Tailscale guide](tailscale.md) and try again.

## I want to start over

1. Delete the **Backup Buddy** integration under Devices & services.
2. Uninstall the add-on. This deletes its settings and what it stores for your friend.
3. Delete the old devices in the Tailscale admin console, so the names are free again.
4. Install and set up again.

## Still stuck

Open an [issue](https://github.com/macokay/ha-backup-buddy/issues) with the log of the add-on and the lines
in Home Assistant's log that mention `backup_buddy`. **Remove login links, codes and keys first.**
