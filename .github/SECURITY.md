# Security

## Reporting a vulnerability

Please report privately: [open a private advisory](https://github.com/macokay/ha-backup-buddy/security/advisories/new). Do not open a public issue.

- Expect a first answer within 7 days.
- A confirmed vulnerability is fixed in a new release as soon as possible, normally within 30 days.
- Please keep the vulnerability private until the fix is released, or for 90 days at most. The disclosure is then published as a GitHub security advisory, with credit to you if you want it.

## Supported versions

Only the latest release receives fixes. The project is under development.

## Security model

- **The receiver must restrict its Tailscale access rules.** The friend's sending device is a member of the
  receiver's network. With Tailscale's default allow-all rule it can reach every device there. See the
  [access rules](../backup_buddy/DOCS.md#access-rules-only-if-you-receive). The add-on cannot check them.
- The add-on talks to Tailscale and to the friend's address from the invitation code, which must be a
  Tailscale address. Backup Buddy does not encrypt anything itself: it refuses to send a backup that Home Assistant has not encrypted.
- The friend who stores your backups can delete them, and cannot read them without your encryption key.
- The web page is only served to the Home Assistant ingress proxy. The integration reads the status with
  a random token, over Home Assistant's internal network.
- An invitation code holds a password and a Tailscale auth key. Send it privately and use one-time keys.
- Passwords and keys are never logged.
- The add-on runs as root inside its own container, as Home Assistant add-ons usually do. It does not use host
  networking and maps none of your folders.

## Supply chain

- The integration has no dependencies outside Home Assistant.
- Base image `tailscale/tailscale`, pinned by digest. Alpine packages: python3, rclone, socat, apache2-utils.
- Actions are pinned to commit SHAs and updated by Dependabot.
