# Tailscale guide

Only the one who **receives** needs this. If you only send, you can skip it: your friend does it for you.

## Why Tailscale needs your attention

When your friend sends a backup to you, your friend's sending device sits **in your Tailscale network**. It
is tagged `tag:backup-sender`, it only makes outgoing connections, and it refuses all incoming ones. But a
new Tailscale network has one rule that lets every device reach everything, and tagged devices are no
exception. Without the rules below, your friend's device could reach every device in your network.

That is why the add-on shows a red warning on its page, and why this is the one step you must not skip.

## 1. The access rules

In the Tailscale admin console, open **Access controls**. In the policy file:

1. **Delete the rule that has `"*"` as its source (`src`).** In a new network it looks like this, in
   `grants` or in the older `acls`:

   ```json
   { "src": ["*"], "dst": ["*"], "ip": ["*"] }
   ```

2. Add the tags and the two grants. This is the same text the add-on shows on its page:

   ```json
   "tagOwners": {
     "tag:backup-inbox": ["autogroup:admin"],
     "tag:backup-sender": ["autogroup:admin"]
   },
   "grants": [
     { "src": ["autogroup:member"], "dst": ["*"], "ip": ["*"] },
     { "src": ["tag:backup-sender"], "dst": ["tag:backup-inbox"], "ip": ["tcp:8080"] }
   ]
   ```

What each part does:

| Part | Meaning |
|---|---|
| `tag:backup-inbox` | The tag on **your** receiving device. The add-on sets it |
| `tag:backup-sender` | The tag on **your friend's** sending device, in your network |
| `tagOwners` | Says who may give out the tags: you, as an admin. A tag must be listed here before a key can use it |
| First grant | Your own devices (members) keep full access to everything. Devices with tags are not members, so this grant does not cover them |
| Second grant | Your friend's device may reach your receiving device on **port 8080 and nothing else** |

If other devices of yours carry tags and need access to things, give them a rule of their own. After this
change a tagged device has only what you list.

### Check it

Add a `tests` section to the policy. Tailscale then refuses to save the policy if it would give your friend
more than you intended, now and when you edit it later:

```json
"tests": [
  {
    "src": "tag:backup-sender",
    "accept": ["tag:backup-inbox:8080"],
    "deny": ["tag:backup-inbox:22", "tag:backup-inbox:8123"]
  }
]
```

Add your own important devices to the `deny` list the same way, for example `"your-laptop:22"`.

## 2. Create a key for your friend

In the admin console go to **Settings → Keys → Generate auth key**, and set:

| Option | Value | Why |
|---|---|---|
| Reusable | **Off** | The key works once, so a leaked key is useless after your friend has used it |
| Ephemeral | **Off** | The device must stay when it is offline, for example while the friend's Home Assistant restarts |
| Pre-approved | **On** | Only needed if you have device approval turned on. Otherwise it does nothing |
| Tags | **`tag:backup-sender`** | This is what puts the access rules to work. The key fixes the tag |
| Expiration | A few days | Your friend has to use it before it runs out |

Copy the key, which starts with `tskey-auth-`, and paste it into **Tailscale key for your friend** on the
add-on's page. It ends up inside your code, and in the add-on's settings until it is replaced.

**Why a key, and not a login link?** A device that is approved through a login link belongs to whoever approves
it, and gets that person's access instead of the tag's. With a key, the tag is fixed by the key itself.

## 3. Check what your friend's device can do

After your friend has connected:

- In **Machines**, a new device called `<your friend's device name>-send` shows up with the tag
  `tag:backup-sender`. It is the one you can delete to cut your friend off.
- Under **Access controls**, the policy's **Preview rules** (select the device) shows that it reaches
  `tag:backup-inbox` on `tcp:8080` and nothing else.
- Tagged devices do not have key expiry. The device stays connected until you delete it.

## Your own receiving device

The add-on's receiving device, tagged `tag:backup-inbox`, joins your network the first time with the login
link on the page. Approve it as yourself. The add-on sets the tag, and it works because you are listed as an
owner in `tagOwners`.

Names and tags can be changed under **Advanced** on the page. If you change a tag, change it in the policy
too.

## Two networks, not one

You receive in **your** Tailscale network and send into **your friend's**. They are separate on purpose: if
one network goes down, or if one of you stops paying attention, only one direction stops. Neither of you
joins the other's network yourselves; only the sending devices cross over.
