## 0.2.11.3

- Tailscale is updated from 1.106.4 to 1.106.6.

## 0.2.11.2

- No changes to how the app works. New version number only.

## 0.2.11.1

- No changes to how the app works. New version number only.

## 0.2.11

- The log no longer starts with a "config file not found" line.

## 0.2.10

- Your friend can no longer get past the size limit and fill your disk. Only the actions Backup Buddy uses are accepted.
- A limit on connections, and slow ones are closed.
- The health check fails when the file server stops answering, so the watchdog restarts the add-on.

## 0.2.9

- No change to the add-on itself. The integration refuses to send an unencrypted backup.

## 0.2.8

- The size guard looks at the disk during an upload, so uploads at the same time cannot go over the limit together.

## 0.2.7

- The file server listens on a local socket instead of a port, so the size limit cannot be bypassed.
- The log says when an upload is refused for lack of room.

## 0.2.6

- Installed from a ready-made image instead of being built on your Home Assistant.

## 0.2.5

- Nothing changes in the add-on itself. The release also publishes ready-made images.

## 0.2.4

- A full disk no longer locks up: uploads that do not fit are refused, deleting and downloading still work.
- Health check for the watchdog. The status call no longer writes to disk each time.
- The page's forms carry a token against forged requests.

## 0.2.3

- Fuller documentation with guides for setup, Tailscale, restore and troubleshooting.

## 0.2.2

- Choose English or Danish for the page. The default follows the browser.

## 0.2.1

- The page lists each backup once and deletes its details file with it.

## 0.2.0

- Setup page in the add-on: choose send, receive or both.
- Invitation code instead of typing addresses and passwords.
- Home Assistant integration that is discovered and shows up as its own backup location.

## 0.1.0

- First version.
