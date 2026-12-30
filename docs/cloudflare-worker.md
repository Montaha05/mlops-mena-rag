# Getting what the Worker needs from Cloudflare

Two things: a free account, and an API token that can deploy a Worker (plus the account id that
goes with it). This page is the click-path, and it separates what was verified against
Cloudflare's own documentation from what was not.

## 1. A free account

Sign up at <https://dash.cloudflare.com/sign-up>. For what the free plan currently includes,
Cloudflare's Workers pricing page is the page that owns that number:
<https://developers.cloudflare.com/workers/platform/pricing/>.
**No free-tier limit is stated here on purpose** — the numbers change, and quoting them from
memory would be worse than pointing at the page that owns them.

## 2. The account id

`wrangler whoami` prints it once you are logged in, and that is the reliable way to read it:

```bash
npx wrangler login
npx wrangler whoami        # prints "Account ID: <32 hex characters>"
```

*Verified:* `wrangler whoami` is the standard way to read the account id, from Wrangler's own
command reference. *Not verified here:* the exact place the id appears in the dashboard
sidebar, because that depends on the current dashboard layout.

## 3. An API token that can deploy a Worker

Cloudflare's documented flow, from
<https://developers.cloudflare.com/fundamentals/api/get-started/create-token/> (their steps,
condensed; wording follows the page):

1. Select your profile icon (top right) → **Settings**.
2. For a user token: **User settings → API credentials → API tokens**. (For an account token:
   **Account settings → Access management → Account API tokens**.)
3. **Create token**.
4. Give it a name, e.g. `mlops-mena-bot deploy`.
5. Under **Policies**, pick a template, or **Start from scratch**.
6. If starting from scratch: **Start with an Account policy**, then choose the scope.
7. Set the access level for each permission.
8. (Optional) Set an expiry, or an IP filter.
9. **Continue to summary**.
10. Review the token on the **Token Summary** screen.
11. **Create token** — the token is shown once.

The permission a deploy needs is write access to **Workers Scripts** under your account.
Cloudflare's template list includes a Workers template, but **that template's exact label was
not verified** while writing this; if you cannot find it, start from scratch and add
`Account → Workers Scripts → Edit` yourself.

Then use it non-interactively, without ever putting it in a file:

```bash
export CLOUDFLARE_API_TOKEN=...      # paste at the prompt; do not save it in the repo
npx wrangler deploy
```

## What the repository never holds

Neither secret is in the repository: the bot token and the webhook secret live as Worker secrets
(`npx wrangler secret put …`), and the deploy token lives in your shell for the length of one
command. `wrangler.toml` here contains no secret and no account id.

## Why a Worker and not a server

A polling bot needs a process that never stops. A Worker needs nothing: Telegram calls the URL
when a message arrives, the Worker answers, and it goes back to sleep. That is why the Worker is
the primary bot path here, and `src/bot.py` (long polling) is the fallback for anyone who
already has a server.
