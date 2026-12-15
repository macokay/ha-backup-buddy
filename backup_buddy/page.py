"""The add-on's one web page: setup, invitation code, status and stored files."""

import html
import json
from urllib.parse import quote

import invite
import settings

esc = html.escape

TEXT = {
    "en": {
        "intro": "Two friends keep each other's encrypted backup.",
        "saved": "Saved. Backup Buddy is restarting; this page reloads by itself.",
        "what": "What do you want?",
        "send": "Only send",
        "send_help": "Your backup is stored at your friend's. You need no Tailscale account.",
        "receive": "Only receive",
        "receive_help": "Your friend's backup is stored here.",
        "both": "Both ways",
        "both_help": "You keep each other's backup.",
        "language": "Language",
        "auto": "Same as the browser",
        "name": "Your name",
        "name_help": "Your friend sees it.",
        "code": "Your friend's code",
        "code_help": "Paste the code your friend sent you.",
        "paired": "Paired with {buddy}. Leave empty to keep it.",
        "friend": "your friend",
        "invite_key": "Tailscale key for your friend",
        "invite_key_help": "In your Tailscale admin console: Settings > Keys > Generate auth key, with the tag {tag}, used once.",
        "invite_key_set": "A key is saved. Leave empty to keep it.",
        "rule": "The access rule your Tailscale network needs",
        "rule_help": "Add these under Access controls.",
        "rule_warning": "Important: a new Tailscale network lets every device reach everything, your friend's too. "
        'Delete the rule that has "*" as its source (src), and use the rules below. Without this your friend\'s device can reach your whole network.',
        "quota": "Room for your friend (GB)",
        "advanced": "Advanced",
        "hostname": "Device name in Tailscale",
        "receive_tag": "Tag of your receiving device",
        "invite_tag": "Tag your friend's device gets",
        "save": "Save and restart",
        "connection": "Connection",
        "node_receive": "Receiving",
        "node_send": "Sending",
        "running": "Connected",
        "starting": "Starting",
        "login_receive": "Open this link and approve the device in your own network:",
        "login_send": "Not connected. The key in the code may be used or expired. Ask your friend for a new code.",
        "your_code": "Your code",
        "your_code_help": "Send it to your friend privately. It holds a password and a key.",
        "no_code": "The code appears when receiving is connected and a Tailscale key is saved.",
        "copy": "Copy",
        "next": "Next step",
        "next_help": "Home Assistant has found Backup Buddy: Settings > Devices & services, then Add. "
        "Turn it on under Settings > System > Backups, with encryption.",
        "stored": "Stored for your friend",
        "used": "used of",
        "full": "The limit is reached. New uploads are refused until you delete files or raise the limit.",
        "empty": "Nothing stored yet.",
        "download": "Download",
        "delete": "Delete",
        "confirm": "Delete this file?",
        "logout": "Leave this network",
        "logout_confirm": "Disconnect from Tailscale? You will have to log in again.",
        "err_mode": "Choose what you want.",
        "err_quota": "The room must be a number.",
        "err_code": "That is not a valid code. Ask your friend to copy all of it.",
        "err_need_code": "Paste your friend's code.",
        "err_hostname": "The device name may only hold a-z, 0-9 and dashes.",
        "err_save": "Home Assistant did not accept the settings. See the add-on log.",
        "err_token": "This page is out of date. Reload it and try again.",
    },
    "da": {
        "intro": "To venner gemmer hinandens krypterede backup.",
        "saved": "Gemt. Backup Buddy genstarter, og siden henter sig selv igen.",
        "what": "Hvad vil du?",
        "send": "Kun sende",
        "send_help": "Din backup gemmes hos din ven. Du skal ikke have en Tailscale-konto.",
        "receive": "Kun modtage",
        "receive_help": "Din vens backup gemmes her.",
        "both": "Begge veje",
        "both_help": "I gemmer hinandens backup.",
        "language": "Sprog",
        "auto": "Som browseren",
        "name": "Dit navn",
        "name_help": "Din ven kan se det.",
        "code": "Din vens kode",
        "code_help": "Indsæt den kode, din ven har sendt dig.",
        "paired": "Parret med {buddy}. Lad feltet være tomt for at beholde det.",
        "friend": "din ven",
        "invite_key": "Tailscale-nøgle til din ven",
        "invite_key_help": "I dit Tailscale admin: Settings > Keys > Generate auth key, med tagget {tag}, til én brug.",
        "invite_key_set": "Der er gemt en nøgle. Lad feltet være tomt for at beholde den.",
        "rule": "Adgangsreglen, dit Tailscale-net skal have",
        "rule_help": "Sæt disse ind under Access controls.",
        "rule_warning": "Vigtigt: et nyt Tailscale-net lader alle enheder nå alt, også din vens. "
        'Slet reglen, der har "*" som kilde (src), og brug reglerne herunder. Ellers kan din vens enhed nå hele dit net.',
        "quota": "Plads til din ven (GB)",
        "advanced": "Avanceret",
        "hostname": "Enhedsnavn i Tailscale",
        "receive_tag": "Tag på din modtager-enhed",
        "invite_tag": "Tag, din vens enhed får",
        "save": "Gem og genstart",
        "connection": "Forbindelse",
        "node_receive": "Modtagelse",
        "node_send": "Afsendelse",
        "running": "Forbundet",
        "starting": "Starter",
        "login_receive": "Åbn dette link, og godkend enheden i dit eget netværk:",
        "login_send": "Ikke forbundet. Nøglen i koden kan være brugt eller udløbet. Bed din ven om en ny kode.",
        "your_code": "Din kode",
        "your_code_help": "Send den privat til din ven. Den indeholder et kodeord og en nøgle.",
        "no_code": "Koden kommer frem, når modtagelsen er forbundet, og der er gemt en Tailscale-nøgle.",
        "copy": "Kopiér",
        "next": "Næste skridt",
        "next_help": "Home Assistant har fundet Backup Buddy: Indstillinger > Enheder & tjenester, og tryk Tilføj. "
        "Slå den til under Indstillinger > System > Backup, med kryptering.",
        "stored": "Gemt for din ven",
        "used": "brugt af",
        "full": "Grænsen er nået. Nye uploads afvises, indtil du sletter filer eller hæver grænsen.",
        "empty": "Der ligger ikke noget endnu.",
        "download": "Hent",
        "delete": "Slet",
        "confirm": "Vil du slette filen?",
        "logout": "Forlad netværket",
        "logout_confirm": "Afbryd forbindelsen til Tailscale? Du skal logge ind igen.",
        "err_mode": "Vælg, hvad du vil.",
        "err_quota": "Pladsen skal være et tal.",
        "err_code": "Det er ikke en gyldig kode. Bed din ven kopiere hele koden.",
        "err_need_code": "Indsæt din vens kode.",
        "err_hostname": "Enhedsnavnet må kun indeholde a-z, 0-9 og bindestreg.",
        "err_save": "Home Assistant tog ikke imod indstillingerne. Se add-on'ens log.",
        "err_token": "Siden er forældet. Genindlæs den, og prøv igen.",
    },
}

STYLE = """
:root{--bg:#fff;--fg:#292c30;--card:#f4f4f5;--line:#d9dadc;--accent:#e2454a}
@media(prefers-color-scheme:dark){:root{--bg:#1d1f22;--fg:#fff;--card:#292c30;--line:#43474d}}
*{box-sizing:border-box}
body{font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg);max-width:42rem;margin:0 auto;padding:1.25rem 1rem 3rem;line-height:1.45}
h1{margin:0;font-size:1.6rem}h2{font-size:1.1rem;margin:0 0 .75rem}p{margin:.4rem 0}
.card{background:var(--card);border-radius:.8rem;padding:1.1rem;margin:1rem 0}
.hint{opacity:.7;font-size:.9rem}
label.field{display:block;margin:.9rem 0 0;font-weight:600}
input[type=text],input[type=password],input[type=number],select,textarea{width:100%;margin:.3rem 0 0;padding:.6rem;font:inherit;background:var(--bg);color:var(--fg);border:1px solid var(--line);border-radius:.5rem}
textarea{font-family:ui-monospace,monospace;font-size:.85rem;word-break:break-all}
.modes{display:grid;gap:.6rem;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr))}
.modes label{border:2px solid var(--line);border-radius:.6rem;padding:.7rem;cursor:pointer;display:block}
.modes label:has(input:checked){border-color:var(--accent)}
.modes input{accent-color:var(--accent);margin:0 .4rem 0 0}
.modes span{display:block;font-size:.85rem;opacity:.7;margin-top:.3rem}
form:has(input[value=send]:checked) .if-receive{display:none}
form:has(input[value=receive]:checked) .if-send{display:none}
button{font:inherit;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:.5rem;padding:.45rem .9rem;cursor:pointer}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600;margin-top:1.1rem}
details{margin-top:.9rem}summary{cursor:pointer}
pre{background:var(--bg);border-radius:.5rem;padding:.7rem;overflow:auto;font-size:.8rem}
.dot{display:inline-block;width:.6rem;height:.6rem;border-radius:50%;background:var(--line);margin-right:.45rem}
.dot.on{background:#3fb27f}
.banner{border:2px solid var(--accent);border-radius:.6rem;padding:.7rem;margin:1rem 0}
table{width:100%;border-collapse:collapse}td.fit{white-space:nowrap;width:1%}td{padding:.4rem .4rem .4rem 0;border-top:1px solid var(--line);word-break:break-all}
a{color:var(--accent)}form.inline{display:inline}
"""


def rule(receive_tag, send_tag):
    return json.dumps(
        {
            "tagOwners": {
                receive_tag: ["autogroup:admin"],
                send_tag: ["autogroup:admin"],
            },
            "grants": [
                # Your own devices keep full access. Tagged devices only get what is listed.
                {"src": ["autogroup:member"], "dst": ["*"], "ip": ["*"]},
                {"src": [send_tag], "dst": [receive_tag], "ip": ["tcp:8080"]},
            ],
        },
        indent=2,
    )


def setup_form(buddy, t, is_open):
    options = buddy.options
    mode = settings.mode_of(options) or "both"
    receive_tag = options.get("receive_tag") or "tag:backup-inbox"
    invite_tag = options.get("invite_tag") or "tag:backup-sender"
    modes = "".join(
        f"<label><input type='radio' name='mode' value='{value}'{' checked' if value == mode else ''}>"
        f"<b>{esc(t[value])}</b><span>{esc(t[value + '_help'])}</span></label>"
        for value in settings.MODES
    )
    if options.get("send_to"):
        code_help = t["paired"].format(buddy=options.get("buddy_name") or t["friend"])
    else:
        code_help = t["code_help"]
    key_help = t["invite_key_help"].format(tag=invite_tag)
    if options.get("invite_key"):
        key_help = f"{t['invite_key_set']} {key_help}"
    chosen = options.get("language") or ""
    languages = "".join(
        f"<option value='{value}'{' selected' if value == chosen else ''}>{esc(label)}</option>"
        for value, label in (("", t["auto"]), ("en", "English"), ("da", "Dansk"))
    )
    form = f"""<form method='post' action='save' autocomplete='off'><input type='hidden' name='_t' value='{esc(buddy.csrf)}'>
<h2>{esc(t["what"])}</h2><div class='modes'>{modes}</div>
<label class='field'>{esc(t["language"])}<select name='language'>{languages}</select></label>
<label class='field'>{esc(t["name"])}<input type='text' name='name' maxlength='40' value='{esc(options.get("name") or "")}'></label>
<p class='hint'>{esc(t["name_help"])}</p>
<div class='if-send'><label class='field'>{esc(t["code"])}<textarea name='code' rows='3' placeholder='{invite.PREFIX}…'></textarea></label>
<p class='hint'>{esc(code_help)}</p></div>
<div class='if-receive'><label class='field'>{esc(t["invite_key"])}<input type='password' name='invite_key' autocomplete='new-password' placeholder='tskey-auth-…'></label>
<p class='hint'>{esc(key_help)}</p>
<label class='field'>{esc(t["quota"])}<input type='number' name='quota_gb' min='1' max='1000' value='{int(options.get("quota_gb") or 10)}'></label>
<p class='banner'>{esc(t["rule_warning"])}</p>
<details><summary>{esc(t["rule"])}</summary><p class='hint'>{esc(t["rule_help"])}</p><pre>{esc(rule(receive_tag, invite_tag))}</pre></details></div>
<details><summary>{esc(t["advanced"])}</summary>
<label class='field'>{esc(t["hostname"])}<input type='text' name='hostname' value='{esc(options.get("hostname") or "backup-buddy")}'></label>
<label class='field if-receive'>{esc(t["receive_tag"])}<input type='text' name='receive_tag' value='{esc(receive_tag)}'></label>
<label class='field if-receive'>{esc(t["invite_tag"])}<input type='text' name='invite_tag' value='{esc(invite_tag)}'></label>
</details>
<button class='primary'>{esc(t["save"])}</button></form>"""
    if is_open:
        return f"<div class='card'>{form}</div>"
    return f"<div class='card'><details><summary><b>{esc(t['what'])}</b> {esc(t[mode])}</summary>{form}</details></div>"


def connection(buddy, t, states):
    if not buddy.nodes:
        return ""
    rows = [f"<div class='card'><h2>{esc(t['connection'])}</h2>"]
    for role, state in states.items():
        running = state.get("BackendState") == "Running"
        label = t["node_" + role]
        status = t["running"] if running else t["starting"]
        url = state.get("AuthURL")
        extra = ""
        if not running and url:
            if role == "receive":
                link = f"<a href='{esc(url)}' target='_blank' rel='noreferrer'>{esc(url)}</a>"
                status, extra = "", f"<p>{esc(t['login_receive'])}<br>{link}</p>"
            else:
                status, extra = "", f"<p>{esc(t['login_send'])}</p>"
        rows.append(
            f"<p><span class='dot{' on' if running else ''}'></span><b>{esc(label)}</b> {esc(status)}</p>{extra}"
        )
        if running:
            confirm = esc(json.dumps(t["logout_confirm"]))
            rows.append(
                f"<details><summary class='hint'>{esc(label)}: {esc(state['Self']['TailscaleIPs'][0])}</summary>"
                f"<form method='post' action='logout' onsubmit=\"return confirm({confirm})\">"
                f"<input type='hidden' name='_t' value='{esc(buddy.csrf)}'><input type='hidden' name='role' value='{role}'><button>{esc(t['logout'])}</button></form></details>"
            )
    return "".join(rows) + "</div>"


def your_code(buddy, t, states, receive_port):
    if not buddy.can_receive:
        return ""
    state = states.get("receive", {})
    key = buddy.options.get("invite_key")
    parts = [f"<div class='card'><h2>{esc(t['your_code'])}</h2>"]
    if state.get("BackendState") != "Running" or not key:
        parts.append(f"<p class='hint'>{esc(t['no_code'])}</p>")
    else:
        code = invite.encode(
            buddy.name,
            f"{state['Self']['TailscaleIPs'][0]}:{receive_port}",
            buddy.password,
            key,
            buddy.options.get("invite_tag") or "tag:backup-sender",
        )
        parts.append(
            f"<p class='hint'>{esc(t['your_code_help'])}</p><textarea id='code' rows='4' readonly>{esc(code)}</textarea>"
            "<button type='button' onclick=\"const c=document.getElementById('code');c.select();"
            f"document.execCommand('copy')\">{esc(t['copy'])}</button>"
        )
    return "".join(parts) + "</div>"


def stored(buddy, t):
    if not buddy.receive:
        return ""
    used = buddy.used()
    parts = [
        f"<div class='card'><h2>{esc(t['stored'])}</h2>",
        f"<p class='hint'>{used / 1024**3:.1f} GB {esc(t['used'])} {buddy.quota / 1024**3:.0f} GB</p>",
    ]
    if used > buddy.quota:
        parts.append(f"<p><b>{esc(t['full'])}</b></p>")
    files = buddy.files()
    if not files:
        parts.append(f"<p class='hint'>{esc(t['empty'])}</p>")
    parts.append("<table>")
    for name, size in files:
        confirm = esc(json.dumps(t["confirm"]))
        parts.append(
            f"<tr><td>{esc(name)}</td><td class='fit'>{size / 1024**2:.0f}&nbsp;MB</td>"
            f"<td class='fit'><a href='file/{quote(name)}' download>{esc(t['download'])}</a></td>"
            f"<td class='fit'><form class='inline' method='post' action='delete' onsubmit=\"return confirm({confirm})\">"
            f"<input type='hidden' name='_t' value='{esc(buddy.csrf)}'><input type='hidden' name='name' value='{esc(name)}'><button>{esc(t['delete'])}</button></form></td></tr>"
        )
    return "".join(parts) + "</table></div>"


def render(buddy, language, message=None, error=None, receive_port=8080):
    t = TEXT[language]
    states = {role: node.status() for role, node in buddy.nodes.items()}
    configured = settings.mode_of(buddy.options) is not None
    parts = [
        f"<!doctype html><html lang='{language}'><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>Backup Buddy</title><style>{STYLE}</style>",
        f"<h1>Backup Buddy</h1><p class='hint'>{esc(t['intro'])}</p>",
    ]
    if message == "saved":
        parts.append(f"<div class='banner'>{esc(t['saved'])}</div>")
        parts.append("<script>setTimeout(()=>location.replace('./'),25000)</script>")
        return "".join(parts)
    if error:
        parts.append(f"<div class='banner'>{esc(t.get(error, t['err_save']))}</div>")
    if configured:
        parts.append(connection(buddy, t, states))
        parts.append(your_code(buddy, t, states, receive_port))
        if (buddy.can_send or buddy.can_receive) and not buddy.added:
            parts.append(
                f"<div class='card'><h2>{esc(t['next'])}</h2><p>{esc(t['next_help'])}</p></div>"
            )
        parts.append(setup_form(buddy, t, is_open=bool(error)))
        parts.append(stored(buddy, t))
    else:
        parts.append(setup_form(buddy, t, is_open=True))
    return "".join(parts)
