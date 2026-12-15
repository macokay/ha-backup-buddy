# Field report: Backup Buddy in a real home

What it runs on, since when, and what we learned. Add to it whenever something worth telling happens. Only claims backed by data from the live install. No names, addresses, IP addresses or serial numbers.

## Getting the numbers in

Two homes on Home Assistant 2026.12.2, amd64, each sending into the other's Tailscale network since December 2026.

## What the numbers said

- Full automatic backups of 0.8 GB and 1.6 GB arrived encrypted at the friend.
- A test backup sent through the integration came down byte for byte identical.

## Still open

- Restore from a friend's copy.
- aarch64.
- Send-only and receive-only on live systems, and pairing two new homes with an invitation code.
