# Tailscale: Aiko away from home

Sets up Tailscale on the home computer, so your phone finds Aiko from anywhere.

Source: [`official/tailscale`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/tailscale). Licence: MIT.

## What it does

Tailscale is **someone else's service** with its own account, terms and privacy policy; the page says so and waits for your «I understand». Then a guide ticks off each step: install, sign in, the same on the phone. After that the Aiko app finds the home computer by its Tailscale address by itself.

## How it works

```mermaid
sequenceDiagram
    participant You as You, at the home computer
    participant Page as The plugin's page
    participant Plugin
    participant TS as Tailscale's own program
    You->>Page: «I understand», Install
    Page->>Plugin: install
    Plugin->>TS: winget install Tailscale.Tailscale
    You->>Page: Sign in
    Page->>Plugin: login
    Plugin->>TS: tailscale up
    TS-->>Plugin: address of its sign-in page
    Page->>You: opens it in your browser
    You->>TS: sign in with your own account
    Plugin->>TS: tailscale status
    Plugin-->>Page: name and addresses of this computer
```

One file: [`server/tailscale_away/__init__.py`](server/tailscale_away/__init__.py). It runs only two programs, `winget` (Windows asks for the administrator's yes itself) and `tailscale`. Where `winget` is missing it opens Tailscale's download page instead. Installing and signing in are accepted only from the app **on the home computer**; a phone sees the state and the guide.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_app` | the page `away` | every request of the page, stamped by Core with `from.here`: whether it comes from the home computer itself |

## What leaves the computer

The plugin itself sends nothing. `winget` downloads the installer, and Tailscale's program talks to Tailscale's servers under your account. Aiko never sees the account or its password.

## Permissions

| Permission | Why |
|---|---|
| `network`: `tailscale.com`, `login.tailscale.com` | the pages it opens in your browser: sign-up, terms, privacy, download, sign-in |

## Its data

None. Removing the plugin does **not** uninstall Tailscale: that is a program of its own, removed in Windows' settings.

## Its own API

No tools: she cannot install or sign in by herself.

**Requests of the page** (`aiko.call({op: ...})`); each answers with whether Tailscale is installed, signed in and on, the computer's name and addresses, and the work in progress

| Request | What it does |
|---|---|
| `state` | only the answer |
| `install` | starts the installation; only at the home computer |
| `login` | starts the sign-in; only at the home computer |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack official/tailscale -o /tmp/tailscale.aiko
```

The package is a plain zip of `plugin.toml`, this README and the code; the same sources always give the same bytes, so you can compare your build with the released one. Its own tests are in [`tests/`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/tailscale/tests) and what a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/tailscale/CASES.md).
