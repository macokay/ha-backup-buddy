# Setup guide

This guide takes you from nothing to a first backup at your friend's, and tells you why each step is
there. The add-on's own page repeats the important parts while you work.

Backup Buddy has two parts: the **add-on** (the connection and the storage) and the **integration** (the
backup location in Home Assistant). You install both, but you set up everything on the add-on's page.

## Before you start

You need:

- Home Assistant 2026.11 or newer, on Home Assistant OS or Supervised.
- A friend who runs Backup Buddy too.
- A Tailscale account **if you receive**. A sender needs none.
- Somewhere safe, outside the places your backups go, for your **encryption key**. Without it a backup is
  worthless, to you and to your friend.

### Which choice fits you?

| Choice | What happens | Tailscale account | You send | You get |
|---|---|---|---|---|
| **Only send** | Your backup is stored at your friend's | Not needed | Nothing | A code from your friend |
| **Only receive** | Your friend's backup is stored at yours | Needed | A code to your friend | Nothing |
| **Both ways** | You keep each other's backup | Needed, each | A code each | A code each |

Most pairs choose **both ways**. If one of you does not want to store the other's backups, or does not want
a Tailscale account, the other one chooses **only receive** and the first one **only send**.

## 1. Install

1. **Integration.** In Home Assistant, go to **Settings → Marketplace**, search for **Backup Buddy**,
   install it and restart Home Assistant. Not in the search results? Select **Add from link** and enter
   `https://github.com/macokay/ha-backup-buddy`.
2. **Add-on.** Go to **Settings → Apps → App store → ⋮ → Repositories**, add
   `https://github.com/macokay/ha-backup-buddy`, install **Backup Buddy**, start it and open its **Web UI**.

The first time, the page asks what you want:

![The first page of the add-on](images/setup-choose.png)

## 2. If you receive

Receiving means your friend's sending device joins **your** Tailscale network. Two things have to be right
before anything else, and the page reminds you of both.

### 2a. Restrict your Tailscale access rules

A new Tailscale network lets every device reach everything. That includes your friend's device. Follow
[the Tailscale guide](tailscale.md#1-the-access-rules) before you go on. It takes two minutes, and it is the
one step the add-on cannot check for you.

### 2b. Create a key for your friend

Create a one-use auth key with the tag `tag:backup-sender`, as described in
[the Tailscale guide](tailscale.md#2-create-a-key-for-your-friend). Copy it.

### 2c. Fill in the page

Choose **Only receive** or **Both ways**, and fill in:

| Field | What to put there |
|---|---|
| Language | English, Danish, or the browser's language |
| Your name | Your friend sees it, as the title of their Backup Buddy integration |
| Tailscale key for your friend | The key from step 2b |
| Room for your friend (GB) | How much of your disk your friend may use. Above it, new uploads are refused |

Select **Save and restart**. The add-on creates a strong password for your friend by itself.

![Receiving, with the access rules shown](images/setup-receive.png)

### 2d. Approve the device

After the restart the page shows a login link under **Connection**. Open it and approve the device in your
own Tailscale network. If you gave the add-on a key for your own device instead (an advanced option in the
Configuration tab), there is nothing to approve.

When it says **Connected**, a box called **Your code** appears:

![The page when everything is connected](images/status.png)

### 2e. Send your code to your friend

The code holds a password and a one-use key, so **send it privately**, not in a group chat. Your friend
pastes it on their page. It works once for a new device, and you can create a new one at any time by saving
a new key.

## 3. If you send

Choose **Only send** or **Both ways** and paste the code your friend gave you in **Your friend's code**.
Select **Save and restart**. You need no Tailscale account: the code carries a key to your friend's network.

![Sending, with a friend's code pasted in](images/setup-send.png)

The page shows **Sending: Connected** when it has reached your friend. If it says the key is used or
expired, ask your friend for a new code.

> **Both ways:** do 2 and 3, each of you. Order does not matter, but your friend's code only works once your
> friend's receiving side is connected.

## 4. Add the integration

Home Assistant finds Backup Buddy by itself: **Settings → Devices & services** shows it as discovered. Select
**Add**. There is nothing to fill in. If it does not show up, see
[troubleshooting](troubleshooting.md#backup-buddy-is-not-discovered).

The names of the entities are in English or Danish. The system language is preselected, and you can change
it under the integration's **Reconfigure**.

## 5. Turn it on for your backups

Only if you send:

1. Go to **Settings → System → Backups → Automatic backups**.
2. Under **Locations**, turn on **Backup Buddy**.
3. Keep **encryption** on. Backup Buddy only sends encrypted backups and says so when one is not, because your friend could read a backup that is not encrypted. Home Assistant shows you an encryption key the first time. **Save it somewhere
   that is not one of your backup locations**, for example a password manager.

Backup Buddy sends whatever Home Assistant puts in the backup. It never looks inside, and your friend cannot
either without your key. Large things such as the media folder are better left out of the backup.

## 6. Check that it works

- Run **Settings → System → Backups → Create backup** once and choose Backup Buddy as a location.
- On your friend's page, **Stored for your friend** now shows the file, and on yours the sensor **Buddy
  online** is on.
- Try the other direction too if you receive: your friend's first automatic backup shows up on your page.

## Changing things later

| You want to | Do this |
|---|---|
| Change the language, your name or the size limit | Open the page, expand **What do you want?**, change it, save |
| Switch between send, receive and both | The same place. Your settings and stored files stay |
| Get a new friend | Choose send, paste the new code. The add-on leaves the old network by itself |
| Send a new code, for example after a leak | Save a new key under **Tailscale key for your friend**. The password stays. To change that too, empty *Password for your friend* in the Configuration tab, restart, and save the page once more |
| Stop for good | Remove the integration, then uninstall the add-on. This deletes what it stores for your friend |
| Cut your friend off at once | Stop the add-on, or delete your friend's device in the Tailscale admin console |
