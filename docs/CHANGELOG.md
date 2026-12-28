# Changelog

## 0.2.11.3

### Security
- Runtime dependency update: Tailscale 1.106.4 to 1.106.6 in the add-on image.

## 0.2.11.2
- Removed an image file from the integration's `brand` folder that Home Assistant does not use. The Marketplace catalog does not accept it. Backup Buddy works as before.

## 0.2.11.1
- No changes to how Backup Buddy works. Released after the repository passed the Marketplace catalog validation with no checks left out.
- Version numbers now have four parts.

## 0.2.11
- The sensor "Receiving paused" is now called "Full" ("Fyldt" in Danish), which is what it means. Existing entity IDs and automations are unchanged, new installs get `binary_sensor.backup_buddy_full`. Fixes #14.
- The add-on log no longer starts with a "config file not found" line. Fixes #15.

## 0.2.10
- Fixed two ways for your friend (or anyone with the receive password) to get past the size limit and fill your disk: copying files on your side, and a second request hidden behind the first. Only the actions Backup Buddy uses are accepted now.
- The receiving side takes at most 32 connections at once and closes a request that takes more than 30 seconds to arrive.
- The health check fails when the file server no longer answers, so the watchdog restarts the add-on. Fixes #13.

## 0.2.9
- A backup that is not encrypted is no longer sent to your friend. It fails with a clear message, since your friend could read it.
- A pull request that changes what goes into the add-on image now has to raise the version, so a change is never left without a build.
- The restore guide says to switch the old machine off first.

## 0.2.8
- Several uploads at the same time can no longer fill the disk together: the guard looks at the disk again while an upload runs.

## 0.2.7
- The size limit can no longer be bypassed: the file server has no network port of its own, so your friend can only reach the guard that keeps the limit.
- The add-on log says when an upload is refused or cut off because there is no room.
- The add-on images are built when a new version is merged, so an update never waits for an image that does not exist yet. Pushing an image is retried.

## 0.2.6
- The add-on is installed from a ready-made image for amd64 and aarch64 instead of being built on your Home Assistant. Updates are faster and the same for everyone.

## 0.2.5
- The list of the friend's backups is kept for five minutes, so the backup page no longer waits for the friend every time. A friend who is offline is noticed after 15 seconds instead of 30.
- CI also builds the add-on for aarch64, and releases publish ready-made images for both processor types.

## 0.2.4
- A full disk no longer locks up: new uploads that do not fit are refused at once, while deleting and downloading keep working.
- The add-on has a health check, so Home Assistant can restart it if it stops (turn on Watchdog).
- The status call no longer writes to disk every time.
- The page's buttons carry a token, so other web pages cannot press them.
- Clear message when the friend has no room.

## 0.2.3
- Guides with screenshots: setup, Tailscale, how it works, restore and troubleshooting. The README and the add-on documentation point to them.

## 0.2.2
- Choose English or Danish for the add-on page. The default follows the browser.

## 0.2.1
- The add-on page lists each backup once and deletes its details file with it.
- Download and delete buttons stay on one line.

## 0.2.0
- First public release.
- Add-on with a setup page: send, receive or both, paired with an invitation code.
- Integration that is discovered from the add-on and adds its own backup location.
