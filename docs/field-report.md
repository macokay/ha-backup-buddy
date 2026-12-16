# Field report: Backup Buddy in a real home

What it runs on, since when, and what we learned. Add to it whenever something worth telling happens. Only claims backed by data from the live install. No names, addresses, IP addresses or serial numbers.

## Getting the numbers in

Two homes on Home Assistant 2026.12.2, amd64, each sending into the other's Tailscale network since December 2026.

## What the numbers said

- Full automatic backups of 0.8 GB and 1.6 GB arrived encrypted at the friend.
- A test backup sent through the integration came down byte for byte identical.
- A 1.4 GB backup stored at the friend's was downloaded through the integration in two minutes over Tailscale. The size matched, it opened with the encryption key, and a wrong key was refused.

## Example automations

These are ideas. Neither of them runs live yet. Replace `notify.mobile_app_your_phone` with your own phone.

```yaml
# Your friend has not answered for a day.
- alias: Backup Buddy friend offline
  triggers:
    - trigger: state
      entity_id: binary_sensor.backup_buddy_buddy_online
      to: "off"
      for: "24:00:00"
  actions:
    - action: notify.mobile_app_your_phone
      data:
        message: Backup Buddy cannot reach your friend.

# Your friend can no longer store backups here.
# Installed before 0.2.11? The entity ID is then binary_sensor.backup_buddy_receiving_paused.
- alias: Backup Buddy full
  triggers:
    - trigger: state
      entity_id: binary_sensor.backup_buddy_full
      to: "on"
  actions:
    - action: notify.mobile_app_your_phone
      data:
        message: Backup Buddy is full. Delete old files or raise the limit.
```

- **Restore, 2026-12-15:** a fresh Home Assistant OS machine was paired as a sender with an invitation code, sent an encrypted backup, was rolled back to an empty state, and restored from the file that the friend's page gave. The user, settings, integration and the app came back, and the app reconnected to the friend by itself. A wrong key was refused.
- **ARM, 2026-12-15:** the aarch64 image started on an ARM board. The file server answered behind the guard, with a password, and Tailscale offered a login link.

## Still open

- Receive-only on a live system.
- Moving a backup over ARM hardware.
