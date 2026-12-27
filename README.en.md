<p align="center">
  <img src="docs/images/banner.svg" alt="RICH LINUX — Cinnamon 26 on Chrome Remote Desktop" width="900">
</p>

<p align="center">
  <a href="https://github.com/ArchDityaa/cinnamon-crd/actions/workflows/lint.yml"><img src="https://github.com/ArchDityaa/cinnamon-crd/actions/workflows/lint.yml/badge.svg" alt="Lint"></a>
  <a href="https://github.com/ArchDityaa/cinnamon-crd/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/runner-ubuntu--26.04-E95420.svg" alt="Runner: Ubuntu 26.04">
  <img src="https://img.shields.io/badge/session-max%206h-orange.svg" alt="Session: max 6h">
  <img src="https://img.shields.io/badge/desktop-Cinnamon-7A2ECF.svg" alt="Desktop: Cinnamon">
  <img src="https://img.shields.io/badge/access-Chrome%20Remote%20Desktop-4285F4.svg" alt="Access: Chrome Remote Desktop">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg" alt="PRs welcome">
</p>

Run a **full Cinnamon desktop** in the cloud, for free — just copy this repo.
Connect from your browser via Chrome Remote Desktop — nothing to install locally.

> [!NOTE]
> **This repo is Cinnamon 26 only.** The GNOME version will be available in a
> **separate repo**. The split is intentional: GNOME (GNOME Shell, extensions,
> Wayland) and Cinnamon (X11, Muffin, Nemo) have very different dependencies
> and configuration, so each variant stays lean, easy to maintain, and gets its
> own CI, docs, and release cycle — and users can pick the repo that matches
> their desktop.

> [!IMPORTANT]
> **A private repo is still recommended; public repos are allowed with a risk
> confirmation.** The workflow prints the authorization form URL (token in the
> `#` fragment) and the E2E key to the logs and Job Summary. On a public repo,
> anyone can read them — someone else could register your desktop to their
> Google account and **hijack your session**. Therefore:
>
> - **Private repo** → the workflow runs right away (safe).
> - **Public repo** → runs only after you tick **`confirm_public`** on the
>   *Run workflow* form. The authorization window is shortened 30 → 15
>   minutes, the default PIN is rejected, and **you bear all consequences**.
>
> **Forks of public repos stay public** and cannot be made private — that is a
> legitimate public path as long as you understand the risk. For the safe
> path, use **Use this template → Create a new repository → Private**. See
> [Repo visibility: private recommended, public at your own risk](#repo-visibility-private-recommended-public-at-your-own-risk).

[Versi Bahasa Indonesia →](README.md)

## Table of Contents

- [Repo visibility: private recommended, public at your own risk](#repo-visibility-private-recommended-public-at-your-own-risk)
- [Good for](#good-for)
- [At a glance](#at-a-glance)
- [What you get](#what-you-get)
- [Desktop variants](#desktop-variants)
- [Screenshots (Cinnamon 26)](#screenshots-cinnamon-26)
- [Requirements](#requirements)
- [Usage (5 steps)](#usage-5-steps)
- [After you connect](#after-you-connect)
- [Limitations & important notes](#limitations--important-notes)
- [Quick troubleshooting](#quick-troubleshooting)
- [Repository layout](#repository-layout)
- [Contributing](#contributing)
- [Credits](#credits)
- [Developer](#developer)

---

## Repo visibility: private recommended, public at your own risk

When the desktop is ready, the workflow serves the Chrome Remote Desktop
authorization form through `scripts/lib/tunnel-manager.py`, which runs several
providers in parallel: **Cloudflare Named Tunnel** and **Tailscale Funnel** (if
you supply your own secrets), **localhost.run**, **Pinggy**, and **Cloudflare
quick tunnel**. Every candidate is verified via DNS, HTTPS, and `/api/health`
with a per-run **nonce** before its URL is announced; the best-priority
candidate becomes primary and the rest stay warm as automatic failover backups.
With no extra secrets, the workflow still runs without any third-party account.

The form uses a **random 128-bit token in the `#` fragment** (never sent to the
tunnel server) and requires the `X-CRD-Token` header. The `start-host` command
is **encrypted end-to-end in the browser** (WebCrypto: PBKDF2-SHA256 120,000
iterations + AES-256-CBC + HMAC-SHA256) with a **16-character E2E key** printed
alongside the URL; the server rejects a wrong token or key (404/400).

The URL, token, and E2E key are intentionally printed to the **Actions log** and
**Job Summary** so you can open it. On a public repo, anyone can read them.
Therefore:

| | **Private repo (recommended)** | **Public repo (with confirmation)** |
|---|---|---|
| Actions minutes | counts against quota (free: 2,000 min/month) | **unlimited** (public runners) |
| Authorization window | ~30 minutes | **~15 minutes** |
| Default PIN `123456` | allowed (not recommended) | **rejected** — `CRD_PIN` secret required |
| Form URL + E2E key | only you (and collaborators) | **readable by anyone** |
| Session-hijack risk | low | **real** — at your own risk |
| Support if hijacked | supported | issues closed (`won't fix`) |

When does a public repo make sense? When the workflow cannot run in your
private repo — the Actions minutes quota is exhausted, Actions is disabled by
org policy, or you are already using a fork (a fork of a public repo
[cannot be made private](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/about-permissions-and-visibility-of-forks)).
In public mode the workflow demands an explicit confirmation: tick
**`confirm_public`** on the *Run workflow* form, and automatic mitigations
kick in (15-minute window, non-default PIN required, submit rate limiting,
risk banner on the form).

> Private-repo logs are still sensitive. Do not share logs, artifacts, or the
> Job Summary containing the form URL and E2E key. Close the form tab when done.

### Bring your own tunnel (optional)

Want a stable URL that does not depend on random public tunnels? Add secrets
under **Settings → Secrets and variables → Actions**:

- **Cloudflare Named Tunnel:** `CLOUDFLARE_TUNNEL_TOKEN` and
  `CLOUDFLARE_TUNNEL_HOSTNAME` (e.g. `crd.example.com`). Create a
  remote-managed tunnel in the Cloudflare dashboard with that public hostname
  and a service ingress of `http://localhost:8787`, then copy the tunnel token.
  Cloudflare manages the DNS record; the workflow downloads `cloudflared` and
  runs it with that token.
- **Tailscale Funnel:** `TS_AUTHKEY`. Enable HTTPS and Funnel on the tailnet
  (including the `funnel` node attribute in the ACL), then add the auth key.
  The workflow installs Tailscale when the secret is present; the manager runs
  `tailscale up` (`--authkey`, `--hostname`, no accept-routes/DNS) + `tailscale
  funnel --bg 8787`. The default hostname is `crd-auth-NNNN`; set the repo
  variable `CRD_TS_HOSTNAME` (hostname label, no domain) for a fixed name. The
  verified URL is `https://<hostname>.<tailnet>.ts.net`.

Optionally set the repo variable `CRD_TUNNEL_PROVIDERS` to choose/order
providers, e.g. `owned,tailscale,localhost.run,pinggy,cloudflare` (`owned` is
an alias for Cloudflare Named). Providers without secrets are skipped, and the
default remains localhost.run, Pinggy, and Cloudflare quick. Provider
credentials are never printed to the manager log.

### Continue OpenCode sessions across runs (optional, Cinnamon 26)

The Cinnamon 26 workflow installs `@opencode/cli` via `npm install -g` and can
persist OpenCode state to the private GitHub repo
`ArchDityaa/gnome-crd-session-backup` (branch `state`), so sessions, config,
provider credentials, `~/.9router`, and uncommitted repo changes survive runner
replacement. Enable it with secrets under **Settings → Secrets and variables →
Actions**:

- `SESSION_BACKUP_TOKEN` — token with read/write access to the private backup repo.
- `SESSION_STATE_PASSPHRASE` — snapshot encryption passphrase (AES-256-CBC +
  PBKDF2 200,000 iterations). Keep a safe copy; snapshots cannot be restored
  without it.

The backup repo intentionally keeps the name `gnome-crd-session-backup` so
existing snapshots keep working.

When running the workflow, the `opencode_state_mode` input selects OpenCode
state behavior:

| Mode | Restore | Sync | Notes |
|---|---|---|---|
| `restore` (default) | Yes | Yes | Existing behavior; falls back to `previous` when `latest` fails, then warns and continues fresh if both fail. |
| `fresh` | No | Yes | Starts from a new state; the old `latest` snapshot is replaced after the first sync (only briefly retained as `previous`). |
| `fresh-no-sync` | No | No | Starts from a new state without touching the old snapshot; the backup stays intact. |

The `fresh` and `fresh-no-sync` modes skip the entire snapshot bundle
(sessions, config, credentials, `.9router`, and repo WIP). Without the secrets
above, the workflow still runs normally in every mode.

Optional: variable `OPENCODE_STATE_REPO` (default
`ArchDityaa/gnome-crd-session-backup`), `OPENCODE_CLI_VERSION` (pin the npm
version), `OPENCODE_SYNC_INTERVAL` (seconds, default 300),
`OPENCODE_SYNC_INITIAL_DELAY` (delay before the first sync, default 60 seconds),
and `OPENCODE_SYNC_RETRY_DELAY` (retry delay after a failed sync, default 30
seconds). Snapshots are synced every 5 minutes plus a final checkpoint before
the job ends (with a safety timeout), and restored before the desktop starts.
`~/.config/gh` is excluded, and so are runtime/log files:
`~/.9router/runtime`, `~/.9router/logs`, `~/.9router/model-catalog*.json`,
`~/.9router/launcher.pid`, `~/.9router/db/backups`, OpenCode log/service/pty,
and SQLite WAL/SHM files (recreated by the online SQLite backup). Uncommitted
repo changes are extracted separately to `~/restore/repo-wip-<snapshot>` (not
applied automatically). Without the secrets above, the workflow runs normally
as before.

---

## Good for

- Experimenting with the Cinnamon desktop environment (themes, applets, panel layouts)
- Testing and running GUI tools (VS Code, Chrome, virt-manager)
- Trying Linux applications in a clean, disposable environment
- Learning the terminal and Linux without risking your own machine

## At a glance

<p align="center">
  <img src="docs/images/workflow-en.svg" alt="Workflow: fork repo, enable Actions, run workflow, Ubuntu runner, form URL, authorize, paste command, device registered, connect, desktop ready" width="900">
</p>

> **Important:** you no longer get the Chrome Remote Desktop auth code at the
> start. The workflow waits until the desktop is ready, then shows a web form.
> The code you create after that is used immediately, so it will not expire
> during installation.

---

## What you get

One **Ubuntu** virtual machine (4 vCPU / 16 GB RAM) with a pre-configured
**Cinnamon** desktop, alive for up to **6 hours**, then it shuts down
automatically. Every run is a clean environment — when it ends, it's gone.
The Cinnamon 26 workflow uses the `ubuntu-26.04` runner so the current Chrome
Remote Desktop package dependencies are available.

| Pre-installed | Notes |
|---|---|
| **Cinnamon Desktop** | Cinnamon 6.4 X11 + Nemo + Muffin — `Cinnamon 26` workflow |
| **Google Chrome** | Ready to sign in to your Google account |
| **VS Code** | `code` |
| **Chrome Remote Desktop** | The main access path |
| **virt-manager + libvirt/QEMU** | For running VMs inside (nested) |
| **Catppuccin Macchiato + Mauve** | GTK/Cinnamon Shell theme, Zafiro Nord Dark Black icons, cursors, JetBrainsMono Nerd Font |
| **Conky + Cava Visualizer** | Cinnamon 26 only: Catppuccin system-info card at the top right (clock, CPU/RAM/Swap/Disk, network, top 4 processes) and a Cava spectrum visualizer at the bottom left that keeps moving without a song (synthetic audio via FIFO) |
| **safe-upgrade** | A drop-in replacement for `apt upgrade` that won't kill your session |

Plus: timezone **Asia/Jakarta (WIB)**, auto-lock/screensaver disabled; the Lock
Screen keyboard shortcut (`Ctrl+Alt+L`) is also cleared. The Cinnamon 26
workflow ships the Catppuccin wallpaper and full theme with a **clean Desktop
(no application shortcuts)** plus **Conky** (top right) and **Cava Visualizer**
(bottom left) desktop widgets that start automatically with the session.

### Desktop variants

This repo ships **one** desktop variant:

| | **Cinnamon 26** |
|---|---|
| Workflow | `.github/workflows/cinnamon.yml` |
| Runner | `ubuntu-26.04` |
| Desktop | Cinnamon 6.4 (`cinnamon` session, X11) |
| CRD device | `cinnamon` |
| File manager | Nemo |
| Note | Animations may stay off under software rendering (llvmpipe); when active, animations are slowed 2x via `CINNAMON_SLOWDOWN_FACTOR=2`; clean Desktop with no application shortcuts |

### GNOME version (separate repo)

The GNOME version is **no longer in this repo** and will be available in a
**separate repo** (a link will be added once that repo is ready). The reasons:

- **Different dependencies:** GNOME needs GNOME Shell, extensions, and its own
  dconf/schemas; Cinnamon uses Cinnamon Shell, Muffin, Nemo, and its own GTK
  ecosystem.
- **Leaner, focused repo:** workflows, scripts, assets, and docs cover a single
  desktop, so they are easier to read and maintain.
- **Independent CI and releases:** each variant has its own testing and update
  cycle without affecting the other.
- **Clear choice for users:** just pick the repo that matches your desktop.

The Cinnamon 26 workflow runs on `ubuntu-26.04`. User `runner` and the web
authorization flow stay the same.

---

## Screenshots (Cinnamon 26)

<p align="center">
  <img src="docs/images/cinnamon-desktop.png" alt="Cinnamon 26 desktop with Catppuccin wallpaper, top-right Conky widget, and bottom-left Cava Visualizer" width="820">
  <br>
  <sub>Cinnamon 26 desktop: Catppuccin wallpaper, Conky at the top right, and Cava Visualizer at the bottom left.</sub>
</p>

<table align="center">
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/cinnamon-menu.png" alt="Cinnamon application menu in the Catppuccin theme" width="400"><br>
      <sub>Application menu</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/cinnamon-themes.png" alt="Cinnamon Settings — Themes: Catppuccin Macchiato + Mauve, Zafiro Nord Dark Black" width="400"><br>
      <sub>Cinnamon Settings → Themes (Catppuccin Macchiato + Mauve)</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/cinnamon-nemo.png" alt="Nemo showing the cinnamon-crd repository" width="400"><br>
      <sub>Nemo (file manager)</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/cinnamon-htop.png" alt="Catppuccin-themed terminal running htop" width="400"><br>
      <sub>Terminal + htop</sub>
    </td>
  </tr>
</table>

<sub>All captured in a Cinnamon 26 workflow session (1024×768) with the
Catppuccin Macchiato + Mauve theme, Zafiro Nord Dark Black icons, JetBrainsMono
Nerd Font, and the Cinnamon panel.</sub>

---

## Requirements

- A **GitHub** account (free). Public repos get unlimited Actions minutes.
- A **Google** account (for Chrome Remote Desktop).
- Chrome/Chromium (to open the Remote Access page).
- No Cloudflare/Tailscale account needed — the default uses localhost.run, Pinggy, and Cloudflare quick. Bring-your-own-tunnel secrets are optional.

No credit card, no server, no self-hosted runner.

---

## Usage (5 steps)

### 1. Set up your repo — private (recommended) or public (at your own risk)

**Safe path:** click **Use this template** → **Create a new repository** →
choose **Private**. Or create an empty private repo, then push/import this
code into it.

**Public path:** a fork or public repo works too — but you must tick
**`confirm_public`** when running the workflow and bear the risk yourself
(see [Repo visibility](#repo-visibility-private-recommended-public-at-your-own-risk)).

### 2. Enable Actions in your repo

**This is the step people most often miss.** GitHub may disable workflows on a
new repo.

> **Settings** → **Actions** → **General** → select **Allow all actions and
> reusable workflows** → **Save**.

### 3. Run the workflow (no auth input)

**Public repo — create the `CRD_PIN` secret FIRST, before running.** The
workflow validates the PIN at the very start of the job and stops within
seconds if the secret is missing (the default PIN `123456` is rejected).
Skip this and the run fails fast — no installation time wasted.

1. Open the **Actions** tab in your repo.
2. Select **Cinnamon 26** in the left sidebar.
3. Click **Run workflow** (top right). **Public repo:** tick
   **`confirm_public`** first — without it the workflow stops with a
   confirmation error.
4. Click the green **Run workflow**.

**Change the PIN:** add a `CRD_PIN` secret under
**Settings → Secrets and variables → Actions → New repository secret**
(value: at least 6 digits). If unset, the default PIN is `123456`.
**On a public repo a non-default `CRD_PIN` is mandatory** — the workflow
refuses to start with the default PIN (fail-fast validation at the beginning
of the job).

### 4. Open the auth form and authorize

After installation finishes (**~20–40 minutes**), the log shows:

```
[OK] FORM OTORISASI SIAP
```

The primary URL, backup URLs, and **E2E key** also appear in the run's **Job
Summary**. A URL is announced only after DNS, HTTPS, and the nonce-checked
`/api/health` pass (up to ~15 minutes), so it can be opened from your phone or
another network. Copy the **E2E key** (`XXXX-XXXX-XXXX-XXXX`) from the log or
Summary and enter it in the form before submitting. If the primary path fails,
the form lists healthy backups and the new primary URL is announced again.

Then:

1. In another tab, open <https://remotedesktop.google.com/headless> and sign in
   to your Google account.
2. Click **Begin** → **Next** → **Authorize**.
3. Under **"Set up another computer" / "Debian Linux"**, copy the **ENTIRE**
   command shown. It looks like:

   ```bash
   DISPLAY= /opt/google/chrome-remote-desktop/start-host --code="4/0Ab..." --redirect-url="https://remotedesktop.google.com/_/oauthredirect" --name=$(hostname)
   ```

4. Paste that command into the form, enter the **E2E key**, and submit.

The form shows live status, including healthy tunnel paths. If registration fails (wrong, expired, or already
used code), get a **NEW code** from the headless page and submit it again in the
same form — **no workflow re-run needed** while the authorization window is open
(~30 minutes on a private repo, ~15 minutes on a public repo; on a public repo
submissions are capped at 3 per run).

The form has been refreshed: responsive two-column layout, a **grayscale
monochrome** theme with **Auto / Light / Dark** modes (top-right button), and
an **ID / EN** language toggle. A 4-step guide, status, countdown, progress bar, and command validation
are shown inline. Use **Paste**, **Clear**, or **Copy device name** to fill it
faster, and <kbd>Ctrl</kbd>/<kbd>Cmd</kbd>+<kbd>Enter</kbd> to submit. Commands
and OAuth codes are **not** stored in the browser; only the language/theme
preferences (`crd.lang`, `crd.theme`) are saved in `localStorage`.

> **Do not share the form URL or E2E key.** The token sits in the `#` fragment
> and the E2E key protects the command; both last for the authorization window
> (~30 minutes on a private repo, ~15 minutes on a public repo).

### 5. Wait & connect

Once the log shows:

```
[OK] CHROME REMOTE DESKTOP READY
```

open <https://remotedesktop.google.com/access>, pick the device named
**cinnamon**, and enter the PIN.

| | |
|---|---|
| **User** | `runner` (passwordless sudo; random OS password per run) |
| **PIN** | `123456` (or your `CRD_PIN` secret) |
| **Device** | `cinnamon` |
| **Duration** | up to ~6 hours, then the VM is shut down automatically |

> The **`cinnamon.yml`** workflow uses the web authorization flow: get the CRD
> command **after** the desktop is ready, then paste it into the form. The
> GNOME version has moved to a separate repo.

---

## After you connect

- **Terminal:** press <kbd>Super</kbd> → search *Terminal*, or use the panel/dash icon.
- **File manager:** **Nemo** on Cinnamon.
- **Upgrade packages safely:**

  ```bash
  sudo safe-upgrade
  ```

  The Cinnamon 26 Desktop is intentionally clean with no application shortcuts
  (including Safe Upgrade). **Do not** run plain `sudo apt upgrade -y` — it can
  restart Chrome Remote Desktop and drop your session.
- **Run VMs (KVM):** `virt-manager`. x86 runners have KVM, so VMs run with
  hardware acceleration.
- **Theme:** Catppuccin Macchiato (Mauve) is already active. Change it via
  **Themes** → *Desktop*; if `cinnamon.css` misbehaves, restore the built-in
  theme with `gsettings set org.cinnamon.theme name ''`.
- **Desktop widgets (Cinnamon 26):** the **Conky** card at the top right shows a
  large clock, date + uptime, host@kernel, CPU/RAM/Swap/Disk bars, network
  speed, and the top 4 processes. The **Cava** visualizer at the bottom left
  shows 28 spectrum bars that keep moving using synthetic audio through a FIFO
  — no song or audio device needed. Both autostart via `~/.config/autostart/`;
  run them manually with `conky -d --pause=2` or
  `~/.local/bin/cava-visualizer-start &`.

---

> ⚠ **Important Security Notice**
>
> The authorization form uses a **random 128-bit token** (in the `#` fragment)
> and a **16-character E2E key**; both act as temporary credentials (~30
> minutes on a private repo, ~15 minutes on a public repo). Anyone who knows
> the URL and E2E key during the window can submit a registration command.
> **Do not share the URL or E2E key**, and close the form tab when done.
>
> **A private repo is still recommended.** A public repo is allowed only after
> a risk confirmation (tick `confirm_public` on the *Run workflow* form); on a
> public repo the URL in the logs/Job Summary is readable by anyone and the
> session can be hijacked — **you bear the consequences yourself**.

## Limitations & important notes

- **6 hours per run, maximum.** This is the GitHub-hosted job limit. Plan your
  work and push results elsewhere, because the VM is destroyed afterwards.
- **Disposable instance.** Nothing persists between runs, except OpenCode state
  in the Cinnamon 26 workflow when the backup secrets are configured (see
  *Continue OpenCode sessions across runs*).
- **Limited auth window.** After the desktop is ready, the web form accepts a
  command for ~30 minutes (private repo) or ~15 minutes (public repo) only. The
  timer resets when the primary URL changes after a failover or tunnel restart,
  so you can open the newly verified replacement URL. If it expires, the
  workflow stops and must be re-run (the `.deb` cache makes re-runs faster).
- **Public tunnels use multiple providers (localhost.run, Pinggy, Cloudflare
  quick; optional Cloudflare Named/Tailscale).** Every candidate is verified via
  DNS + HTTPS + nonce-checked `/api/health`; the primary is chosen by priority
  and fails over to warm backups. Free providers have no SLA. If the manager
  dies, the workflow restarts it up to 3 times and announces the new verified
  URL.
- **Use within GitHub Actions ToS.** GitHub permits Actions for *production,
  testing, deployment, or publication* of software. This repo is intended for
  **experiments and tool testing**; don't use it as general-purpose hosting or
  for crypto mining.
- **Credential safety:**
  - The form uses a **random 128-bit token** in the `#` fragment + the
    `X-CRD-Token` header, and encrypts the command **E2E** with a 16-character
    key. Anyone who knows the URL and E2E key during the window can submit a
    registration command. **Do not share the URL or E2E key**, and close the
    form tab when done.
  - **Private repo recommended; public repo at your own risk.** On a public
    repo, logs and the **Job Summary** (including URL, fragment token, and E2E
    key) are readable by anyone — the session can be hijacked. Public mode
    forces a confirmation (`confirm_public`), a 15-minute window, a non-default
    PIN, and capped submissions; the risk can still not be eliminated, and
    **hijacked sessions are unsupported**.
  - The OAuth code (`--code=...`) is still **single-use**. It is created after
    the desktop is ready, so it won't expire during installation.
  - Change the default PIN `123456`. CRD access still requires your Google
    login, but a strong PIN is recommended — and **mandatory** on a public
    repo.
- **Staying up to date:** a private copy does not auto-update. Pull changes from
  the source repo manually (`git pull` / re-import) to get the latest fixes.

---

## Quick troubleshooting

| Problem | Cause & fix |
|---|---|
| Workflow missing from the Actions tab | Actions not enabled → **Settings → Actions → General → Allow all actions**. |
| Workflow stops with "Konfirmasi diperlukan" | Public repo without risk confirmation. Tick **`confirm_public`** on the *Run workflow* form (at your own risk), or use a private copy (**Use this template → Private**). |
| Form URL does not appear | Check the **Authorize & Register Chrome Remote Desktop (Web UI)** step log. If you see `[FAIL] Tunnel publik tidak lolos verifikasi`, re-run the workflow (the `.deb` cache is reused). |
| Form shows 502/1033 or fails to load | Try the backup URL shown in the log/form (the primary path may be failing over). If no URL is shown yet, the manager is still waiting for DNS + HTTPS + nonce verification. |
| Form rejects submit: "Kunci E2E salah" | Re-copy the `XXXX-XXXX-XXXX-XXXX` key from the log/Job Summary (not the URL token). It changes every run. |
| Registration through the form fails | The OAuth code expired or was already used. Get a **fresh** command at <https://remotedesktop.google.com/headless>, then submit it again in the same form. No re-run needed while the authorization window is open. |
| Submit rejected "Terlalu banyak percobaan"/"Batas percobaan" | You are on a public repo: submissions are rate-limited (10/min) and capped at 3 per run. Wait ~1 minute, or re-run the workflow. |
| Workflow stops with "Mode publik menuntut CRD_PIN non-default" | A public repo rejects the `123456` PIN. Create the **`CRD_PIN`** secret (min. 6 digits, not 123456) under **Settings → Secrets and variables → Actions**, then re-run. |
| The authorization window expired | The workflow stops. Re-run it; the `.deb` cache makes installation much faster. |
| Device not shown in Remote Access | Wait until the log shows `[OK] CHROME REMOTE DESKTOP READY`. If it's still missing, refresh the page and check `systemctl status chrome-remote-desktop@runner`. |
| Session drops while updating packages | You used plain `apt upgrade`. Use `sudo safe-upgrade`. |
| Odd resolution / small screen | Cinnamon 26 uses `1024x768` (4:3, matching the user's environment). The X11 variant registers the mode via `xrandr`/RandR. Adjust via *Settings → Displays*. |
| `virt-manager`: libvirt "Permission denied" | Log out and back in to the desktop session, or restart `chrome-remote-desktop@runner`. |
| Cinnamon: black screen after connecting | Try the `cinnamon2d` fallback: change the `exec` line in `~/.chrome-remote-desktop-session` to `exec /usr/bin/cinnamon-session --session cinnamon2d`, then restart `chrome-remote-desktop@runner`. |
| Cinnamon: animations don't run | This can happen when Cinnamon detects software rendering (llvmpipe) and disables effects. When animations are active, the workflow slows them 2x via `CINNAMON_SLOWDOWN_FACTOR=2`. |
| `Cannot access KVM` | KVM is available on x86 runners. Check `ls -l /dev/kvm`; if it exists but still fails, open an issue with the run log. |

Full guide: [`docs/troubleshooting.md`](docs/troubleshooting.md) ·
FAQ: [`docs/faq.md`](docs/faq.md) ·
How to add screenshots: [`docs/adding-screenshots.md`](docs/adding-screenshots.md) ·
Development guide: [**Wiki**](https://github.com/ArchDityaa/cinnamon-crd/wiki)

---

## Repository layout

```
.
├── .github/
│   ├── workflows/
│   │   ├── cinnamon.yml         # Cinnamon 26 workflow (X11, device 'cinnamon')
│   │   └── lint.yml             # CI: actionlint + yamllint + shellcheck
│   ├── ISSUE_TEMPLATE/
│   └── dependabot.yml
├── scripts/
│   ├── cinnamon/                # one script per Cinnamon 26 workflow step
│   │                            # (+ cava-visualizer.py: desktop visualizer)
│   ├── crd-web-auth.py          # auth form server (header token + E2E + status)
│   ├── lib/
│   │   ├── crd-tunnel.sh        # bash wrapper for tunnel-manager
│   │   ├── opencode-state.sh    # OpenCode state encryption/API helper
│   │   ├── tunnel-manager.py    # multi-provider orchestration + failover
│   │   └── tunnel_verify.py     # DNS + HTTPS + nonce health verification
│   └── safe-upgrade.sh          # session-safe upgrade helper
├── assets/
│   └── cinnamon/                # apt pins, dconf, .desktop, session, autostart,
│                                # conky/ + cava/ (desktop widgets)
├── docs/
│   ├── images/                  # banner, workflow flow, Cinnamon 26 screenshots, badges
│   ├── adding-screenshots.md
│   ├── troubleshooting.md
│   └── faq.md
├── .yamllint.yml                # YAML linter configuration
├── README.md                    # Indonesian
├── README.en.md                 # this file
├── CHANGELOG.md
└── LICENSE
```

Every substantive workflow `run:` block simply calls one script under `scripts/cinnamon/`
(strict 1:1 extraction). Static content such as apt pins, dconf, `.desktop`
files, session templates, and desktop widget assets lives in `assets/cinnamon/`,
keeping the YAML short and readable.

---

## Contributing

Pull requests are very welcome. All YAML, workflows and shell scripts are
validated automatically by the **Lint** CI on every push to `main` and every
pull request.

Run the same linters locally before pushing:

```bash
pip install yamllint
yamllint .
# shellcheck reads the repo rules from .shellcheckrc (SC2016/SC2034/SC2012
# are intentional); -x follows sourced files.
find scripts assets -name '*.sh' -print0 | xargs -0 shellcheck -x
python3 -m py_compile scripts/crd-web-auth.py scripts/cinnamon/cava-visualizer.py scripts/lib/*.py
python3 -m unittest discover -s tests -v
# actionlint: https://github.com/rhysd/actionlint
actionlint -ignore SC2016 -ignore SC2034 -ignore SC2012 \
  -ignore 'label "ubuntu-26.04" is unknown'
```

---

## Credits

- [Catppuccin](https://github.com/catppuccin) — GTK theme, cursors, terminal, wallpaper
- [Zafiro Nord Dark](https://github.com/zayronxio/Zafiro-Nord-Dark) — Cinnamon 26 icon theme
- [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts) — JetBrainsMono
- Google Chrome Remote Desktop
- [Simple Icons](https://simpleicons.org/) — social icons (CC0)

---

## Developer

<div align="center">
  <a href="https://github.com/ArchDityaa" title="GitHub: ArchDityaa"><img src="docs/images/archdityaa.png" width="96" height="96" alt="ArchDityaa"></a>
  <h3>ArchDityaa</h3>
  <p><sub>Developer &amp; maintainer · <a href="https://masadityaaa.vercel.app" title="Portfolio: masadityaaa.vercel.app">masadityaaa.vercel.app</a></sub></p>
  <p>
    <a href="https://github.com/ArchDityaa" title="GitHub: ArchDityaa"><img src="docs/images/badges/github.svg" height="34" alt="GitHub: ArchDityaa"></a>
    <a href="https://www.instagram.com/aaaditz_/" title="Instagram: aaaditz_"><img src="docs/images/badges/instagram.svg" height="34" alt="Instagram: aaaditz_"></a>
    <a href="https://www.tiktok.com/@kiraadityaa" title="TikTok: kiraadityaa"><img src="docs/images/badges/tiktok.svg" height="34" alt="TikTok: kiraadityaa"></a>
    <a href="https://wa.me/6281553362795" title="WhatsApp: 0815-5336-2795"><img src="docs/images/badges/whatsapp.svg" height="34" alt="WhatsApp: 0815-5336-2795"></a>
  </p>
  <p><sub>© ArchDityaa · <a href="LICENSE">MIT License</a> · <a href="#table-of-contents">Back to top ↑</a></sub></p>
</div>
