# How it works

## The big picture

```mermaid
flowchart LR
  subgraph A["Anna's home"]
    A_HA["Home Assistant"] -->|"encrypted backup"| A_S["Add-on: sending device"]
    A_R["Add-on: receiving device and storage"]
  end
  subgraph B["Bo's home"]
    B_HA["Home Assistant"] -->|"encrypted backup"| B_S["Add-on: sending device"]
    B_R["Add-on: receiving device and storage"]
  end
  A_S -->|"Bo's Tailscale network, port 8080 only"| B_R
  B_S -->|"Anna's Tailscale network, port 8080 only"| A_R
```

Each home runs the same add-on. It has two Tailscale devices, one for each direction, and they live in two
different Tailscale networks:

- The **receiving device** is in **your** network. Your friend's sender connects to it.
- The **sending device** is in **your friend's** network. It only makes outgoing connections.

## What runs where

| Part | Where | What it does |
|---|---|---|
| Integration `backup_buddy` | Home Assistant | A backup location. Sends, lists, downloads and deletes backups, and shows the sensors |
| Add-on, page | Add-on container, port 8099 | The setup page, shown inside Home Assistant. Also the status for the integration |
| Add-on, receiving device | Add-on container | A Tailscale device in your network, in userspace mode |
| Add-on, storage | Add-on container | A password-protected file server (rclone, WebDAV) on a local socket, so no network port of its own, behind a small guard on `127.0.0.1:8080` that only lets through the actions Backup Buddy uses, refuses uploads that do not fit and limits the number of connections. The guard is the only thing your friend can reach, through the receiving device. The guard says in the add-on log when it refuses or cuts off an upload |
| Add-on, sending device | Add-on container | A Tailscale device in your friend's network, with all inbound connections refused |
| Add-on, forwarder | Add-on container, port 8081 | Passes the integration's uploads through the sending device to your friend |

The add-on does not use host networking, publishes no ports on your machine, maps none of your folders, and
only knows its own `/data`.

## What happens when a backup is made

1. Home Assistant makes the backup, and **encrypts it** with your key. A backup that is not encrypted is refused at the next step, so it never leaves your home.
2. For each location, it hands the backup to the location's agent. For Backup Buddy that is the integration.
3. The integration sends the file to the add-on's forwarder, which sends it through the sending device into
   your friend's network, to port 8080 on your friend's receiving device.
4. Your friend's file server checks the password and stores the file.
5. The integration asks your friend's file server how big the file is. If it is not the size that was sent,
   the half file is deleted and the backup is reported as failed for this location.
6. Only then it stores a small details file next to it. The details file is what makes the backup show up in
   your list, so a backup is never listed before it has fully arrived.

Listing, downloading and deleting work the same way. Home Assistant's own retention (number of copies)
decides which backups are deleted.

## What your friend can and cannot do

| | |
|---|---|
| Read your backups | **No.** They are encrypted with your key, which your friend never sees |
| Delete your backups | **Yes.** It is their disk. Keep another copy elsewhere |
| Fill your disk | Only up to the limit you set. Above it, new uploads are refused at once, so a backup that does not fit never starts. Your friend can still delete old backups, and you can still download them |
| Reach your Home Assistant or other devices | **No**, if the [access rules](tailscale.md) are in place. Their sending device can only reach port 8080 of your receiving device |
| Reach your Tailscale network at all | Only through that one device and that one port |
| Learn your address | They see your Tailscale address of the receiving device, and the name you wrote on the page |

## What you can and cannot do to your friend

Exactly the same, the other way around. The password in the code only opens the file server of whoever gave
you the code.

## Trust and secrets

| Secret | Where it lives | Who can see it |
|---|---|---|
| Your encryption key | Home Assistant, which needs it to make and open backups, and your own safe copy. It is not in the add-on | You. Keep the safe copy away from the backups |
| Password for your friend | In the add-on's settings and in your code | You, and your friend |
| One-use Tailscale key | In your code, and in the add-on's settings until replaced | You, and your friend. Useless after use |
| Status token | Add-on `/data`, and the integration's settings | The integration. It lets it read the status, including your friend's password for sending |

The page is only served to Home Assistant's ingress proxy. The status endpoint needs the token and is on
Home Assistant's internal network only. Neither is reachable from either Tailscale network. Passwords and
keys are never written to the log.

### What it does not protect against

A security hole in Tailscale, rclone or socat could give code execution **inside the add-on's container**,
and the container has ordinary network access from your Home Assistant. Keep Home Assistant and the add-on
up to date, and keep your Tailscale rules tight, so a break-in there does not lead further.

## What is left out of backups

The files stored for your friend are not part of your own Home Assistant backups, so you do not store your
friend's backup in your own.

## When something goes down

| What fails | Effect |
|---|---|
| Your Tailscale network | Your friend's backup can no longer reach you. Your own sending still works |
| Your friend's Tailscale network | Your sending stops. Receiving still works |
| Your friend's Home Assistant | Your backups cannot be sent until it is back. Local and other locations are unaffected |
| Your disk fills up | New uploads are refused and the sensor **Receiving paused** turns on. Deleting and downloading still work, so your friend's retention can make room by itself |

Home Assistant reports a failed location for that backup only. The other locations are not affected.

## How the add-on is delivered

When a new version of the add-on is merged to `main`, GitHub Actions builds the image for amd64 and aarch64 and
publishes it at `ghcr.io/macokay/<arch>-backup-buddy`, before anything is tagged. A version that is published is
never overwritten. The release waits for both images and fails if they are missing. Home Assistant pulls that
image, so what you run is exactly what CI built. The `Dockerfile` is still in the repository, and CI builds it on
every change.

## Code layout

| Folder | Content |
|---|---|
| `backup_buddy/` | The add-on: `app.py` (devices, storage, forwarder, web server), `page.py` (the page), `settings.py` (form to settings), `invite.py` (the code), `supervisor.py` (calls to Home Assistant's Supervisor) |
| `custom_components/backup_buddy/` | The integration |
| `tests/` | Tests of both |
