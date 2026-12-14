# Security

## Reporting a vulnerability

Please report privately: [open a private advisory](https://github.com/macokay/ha-backup-buddy/security/advisories/new). Do not open a public issue.

- Expect a first answer within 7 days.
- A confirmed vulnerability is fixed in a new release as soon as possible, normally within 30 days.
- Please keep the vulnerability private until the fix is released, or for 90 days at most. The disclosure is then published as a GitHub security advisory, with credit to you if you want it.

## Supported versions

Only the latest release receives fixes. The project is under development.

## Security model

- The add-on talks to Tailscale and to the one address in *Send to*. Backups are encrypted by Home Assistant before they leave.
- The status page is only served to the Home Assistant ingress proxy, to administrators.
- Passwords and keys are never logged.

## Supply chain

- Base image `tailscale/tailscale`, pinned by digest. Alpine packages: python3, rclone, socat, apache2-utils.
- Actions are pinned to commit SHAs and updated by Dependabot.
