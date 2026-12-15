<p align="center">
  <img src="custom_components/backup_buddy/brand/icon.png" alt="Backup Buddy" width="120" />
</p>

<h1 align="center">Backup Buddy</h1>

<p align="center">
  Keep each other's encrypted Home Assistant backup. Two friends, over Tailscale, with no cloud service and without opening your network to each other.
</p>

<p align="center">
  <a href="https://www.home-assistant.io/integrations/marketplace/"><img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg" alt="Home Assistant Marketplace: custom repository" /></a>
  <a href="https://github.com/macokay/ha-backup-buddy/releases"><img src="https://img.shields.io/github/v/release/macokay/ha-backup-buddy" alt="GitHub release" /></a>
  <a href="https://github.com/macokay/ha-backup-buddy/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License" /></a>
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/macokay"><img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-%23FFDD00.svg?logo=buy-me-a-coffee&logoColor=black" alt="Buy Me A Coffee" /></a>
</p>

---

## Features

- Set up on one page: only send, only receive, or both ways
- One invitation code instead of addresses and passwords
- Discovered by Home Assistant and shown as its own backup location, with nothing to fill in
- Stored files can be downloaded and deleted on the add-on's page
- Size limit, so a friend cannot fill your disk
- Danish and English

---

## Requirements

| Requirement | Version / Details |
|---|---|
| Home Assistant | 2026.11 or newer, Home Assistant OS or Supervised |
| Processor | Tested on amd64. aarch64 is not tested |
| Tailscale | An account is only needed to receive. The sender needs none |
| A friend | Running Backup Buddy too |

---

<!-- ha-marketplace:exclude-start -->
## Installation

Backup Buddy has two parts: the **integration** (the backup location) and the **add-on** (the connection and
the storage). Install both.

### Integration, via the Marketplace

1. In Home Assistant, go to **Settings → Marketplace**.
2. Select **Add from link** in the upper right corner.
3. Enter `https://github.com/macokay/ha-backup-buddy` and select **Add**. Home Assistant asks you to connect a GitHub account the first time.
4. Open **Backup Buddy** in the list and select **Install**.
5. Restart Home Assistant.

### Add-on

1. Go to **Settings → Apps** (formerly Add-ons) and open the app store.
2. Select **⋮ → Repositories** and add `https://github.com/macokay/ha-backup-buddy`.
3. Install and start **Backup Buddy**, then open its **Web UI**.

---
<!-- ha-marketplace:exclude-end -->

## Configuration

**If you receive, you must restrict your Tailscale access rules first.** A new Tailscale network lets every
device reach everything, including your friend's. See the [access rules](backup_buddy/DOCS.md#access-rules-only-if-you-receive).

Everything is set up on the add-on's page:

| Choice | What happens | You exchange |
|---|---|---|
| Only send | Your backup is stored at your friend's | Your friend sends you a code |
| Only receive | Your friend's backup is stored here | You send your friend a code |
| Both ways | You keep each other's backup | You each send a code |

Then Home Assistant shows **Backup Buddy** as discovered under **Settings → Devices & services**. Add it.
If you send, turn it on under **Settings → System → Backups**, with **encryption**.

The full steps are in the [documentation](backup_buddy/DOCS.md).

---

## Data

### Entities

| Entity | Type | Enabled | Description |
|---|---|---|---|
| Buddy online | Binary sensor | Yes, when you send | Your friend's storage answers |
| Receiving paused | Binary sensor | Yes, when you receive | The size limit is reached |
| Last backup from buddy | Sensor | Yes, when you receive | When your friend's newest backup arrived |
| Stored for buddy | Sensor | | How much your friend's backups take up |

The language of the entity names, Danish or English, follows the system language when you add the
integration and can be changed under **Reconfigure**.

### How it stays closed

You receive in your own Tailscale network and send into your friend's, each through a separate node in
userspace mode. The add-on does not use host networking, publishes no ports and maps none of your folders.
With the access rules in place, only the backup port of the receiving node answers, behind a password. The
sending node refuses all inbound connections.

A security hole in Tailscale, rclone or socat could still give code execution inside the container, which has
ordinary network access from your Home Assistant.

---

## Updating

**Integration:** new versions appear under **Settings → Updates**. Restart Home Assistant after the update.

**Add-on:** new versions appear under **Settings → Updates** too.

---

## Known Limitations

- Restoring from a friend's copy has not been tested yet. Keep another copy elsewhere.
- Send-only and receive-only have not run on live systems, only both ways.
- Your friend can delete your backups. They cannot read them without your encryption key.
- Uninstalling the add-on deletes what it stores for your friend.
- Under backup locations it is named "Backup Buddy", without your friend's name.

---

## Credits

Built on [Tailscale](https://tailscale.com) and [rclone](https://rclone.org). Not affiliated with either.

More: [field report](docs/field-report.md), [CHANGELOG](docs/CHANGELOG.md), [contributing](.github/CONTRIBUTING.md), [security](.github/SECURITY.md).

---

## License

&copy; 2026 Mac O Kay. Licensed under the MIT License. See [LICENSE](LICENSE) for details.
