---
name: login
description: 'Direct-User: sign in to Majordomo with your git provider (browser, or a device code), sign out, or show who is signed in. Stores Majordomo''s session token in ~/.majordomo/credentials.json; the token is never printed.'
argument-hint: '[majordomo-api-url] [--device] [--provider github|bitbucket] | logout | whoami'
disable-model-invocation: true
---

# /md-sdlc:login

Usage: `/md-sdlc:login [majordomo-api-url] [--device] [--provider github|bitbucket]`,
`/md-sdlc:login logout`, `/md-sdlc:login whoami`

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first, in particular §9 (the helper) and §10
(login, credentials and Majordomo). **Never print, echo or read out the token**,
and never open the credentials file yourself: use `mdsync whoami`.

- **`logout`:** run `mdsync logout` and show its output. Stop.
- **`whoami`:** run `mdsync whoami` and show its output. Stop.

Otherwise, signing in:

1. Build the arguments for the helper: a URL argument becomes
   `--url <majordomo-api-url>` (Majordomo's API base, including `/sdlc/v1`; it is
   stored with the login, so later commands need no `BACKEND_API_URL`), and
   `--device` / `--provider <p>` pass through. With no URL, the helper uses
   `BACKEND_API_URL` from the environment, `./.env` or `~/.majordomo/.env`, or the URL of the last
   login; if none is set it says so -- ask the user for Majordomo's URL then.
   The sign-in is for `TENANT_ID` / `WORKSPACE_ID` (environment, `./.env` or `~/.majordomo/.env`,
   layout.md §10): if the helper says Majordomo needs them, ask the user for the
   repo's tenant and workspace ids, have them set, and sign in again.
2. **Browser (default)** is two commands, so the link is shown **before** the
   browser opens, in every agent:
   1. Run `mdsync login --start [--url ...] [--provider ...]` (a normal,
      foreground command; it takes a few seconds). It prints
      `Sign-in link (single-use, valid for 5 minutes):` and the URL, then
      exits. It does not open a browser.
   2. **Show the link first.** Before running anything else, write a
      message whose **first line is the full URL**, copied verbatim from the
      `--start` output, as a clickable link, then say: a browser tab will
      open on it next; if it doesn't, or opens on the wrong machine (WSL,
      containers, remote shells), click the link to open it in any browser;
      it is single-use and valid for 5 minutes. The command's collapsed
      output does not count: the user cannot see it, so the URL must be
      written out in your own message text. Never refer to "the link above"
      or "the link printed earlier" instead of writing the URL, and never
      leave it for the final report.
   3. Then run `mdsync login --wait` with a 600000 ms timeout: it prints the
      link again, opens the browser at it and waits until the sign-in is over.
      In Claude Code run it **in the background** (`run_in_background`). A
      background command's output is shown to the user only when it exits,
      which can be after the sign-in, so **a few seconds after starting it,
      read its output file once**. If it says `Could not open a browser`,
      send the user a message at once with the full URL written out (first
      line, as in step 2; not "the link above") so they can click it;
      otherwise just wait for the exit
      notification (don't keep polling). In an agent that can't run
      commands in the background (Codex), run it in the foreground.
      Then go on to step 4.
   - If `--start` prints an `error:` line instead, report it as in step 4.
   - If `--start` says no browser can be opened, it has started the device
     flow instead: show the URL and code it printed and continue with step 3's
     second half.
3. **Device (`--device`):** run `mdsync login --device [--url ...] [--provider ...]`.
   (Bitbucket has no device flow: the helper refuses it, so sign in to
   Bitbucket with the browser.) It prints a URL and a code: show both to the
   user and ask them to open the
   URL, enter the code, and tell you when done. Then run
   `mdsync login --device --wait` with the 600000 ms timeout.
4. Finish with `mdsync whoami` and report who is signed in, to which Majordomo server,
   and until when. On an `error:` line or timeout, report it as it is and include
   the sign-in link (browser flow) or the URL and code (device flow) that the
   helper printed, so the user can try again. On a successful sign-in, the link
   is single-use and cannot be reused, so do not repeat it.
