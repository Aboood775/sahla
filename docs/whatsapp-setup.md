# Connecting a WhatsApp number (Meta Cloud API)

Sahla talks to WhatsApp **only through Meta's official WhatsApp Cloud API**. Unofficial libraries get numbers banned.

This guide connects Meta's free **test number** to Sahla, so you can chat with your bot from your own phone.

> **Using the deployed app (Vercel)?** Skip the tunnel (step 4). The callback URL is `https://sahla-api.vercel.app/webhooks/whatsapp`, and `WHATSAPP_APP_SECRET` / `WHATSAPP_VERIFY_TOKEN` go in the `sahla-api` project's environment variables (redeploy after changing them).

## 0. What you need
- A Facebook account, and a **Meta for Developers** account (free): <https://developers.facebook.com>
- Sahla running locally: Redis, the backend on `localhost:8000`, the worker, and the dashboard (see the README).
- A tunnel so Meta can reach your laptop. We use **Cloudflare quick tunnels**: they're free and need no account.

## 1. Server secrets (`.env` in the repo root)
```env
WHATSAPP_VERIFY_TOKEN=<any long random string you choose>
WHATSAPP_APP_SECRET=<from step 3>
FERNET_KEY=<generate once, see below>
```
Generate a Fernet key:
```powershell
uv run --directory backend python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
> Never commit `.env`. If you change `FERNET_KEY`, the saved access tokens can no longer be decrypted, so reconnect the number afterwards.

## 2. Create the Meta app
1. <https://developers.facebook.com/apps> → **Create app**, use case **Other**, app type **Business**.
2. On the app dashboard, add the **WhatsApp** product and pick (or create) a business portfolio.
3. Open **WhatsApp → API Setup**. Meta gives you a free test number. From this page you need:
   - **Phone number ID**
   - **WhatsApp Business Account ID**
   - **Temporary access token**. It expires after 24 hours. For a permanent one, see *Permanent access token* below.
4. In the **To** field, add your own phone number as a test recipient and confirm it with the code Meta sends you.

## 3. App secret
**App settings → Basic → App secret → Show**. Put it in `WHATSAPP_APP_SECRET`, then restart the backend and the worker. Sahla rejects any webhook call whose `X-Hub-Signature-256` doesn't match this secret.

## 4. Expose the backend with a tunnel
```powershell
winget install --id Cloudflare.cloudflared
```
```powershell
cloudflared tunnel --url http://localhost:8000
```
It prints a URL like `https://random-words.trycloudflare.com`. Keep that window open. The URL changes every time you restart the tunnel.

## 5. Configure the webhook in Meta
**WhatsApp → Configuration → Webhook → Edit**:
- **Callback URL:** `https://random-words.trycloudflare.com/webhooks/whatsapp`
- **Verify token:** the same value as `WHATSAPP_VERIFY_TOKEN`

Click **Verify and save**. Meta calls `GET /webhooks/whatsapp`, and Sahla answers the challenge.

Then under **Webhook fields**, subscribe to **messages**.

**Publish the app.** Meta does not deliver real messages to an unpublished app, even from your own test phone. Publishing is free but needs a **Privacy policy URL** in **App settings → Basic**. Sahla has one at `/ar/privacy`. Then use **Publish**. With the test number, the bot still only talks to the recipients you added.

## 6. Connect the number in the dashboard
Open **Settings → WhatsApp connection** and enter the display number, Phone number ID, WABA ID and access token, then click **Connect number**.

Sahla stores the token encrypted and checks it with Meta. The badge turns to **Connected** when Meta accepts it.

Connecting also **subscribes the Sahla app to the WhatsApp Business Account** (`POST /{waba_id}/subscribed_apps`). Without that subscription Meta sends the account's messages to no app at all.

## 7. Test
Send a WhatsApp message from your phone to the test number, for example «بكام الكشري الكبير؟». Behind the scenes:
1. Meta → `POST /webhooks/whatsapp`. The signature is checked, the message is queued, and Meta gets 200 right away.
2. The worker picks it up: routes it by `phone_number_id`, drops duplicates (Meta retries), rate-limits per customer, marks it read with a typing indicator, and runs the agent.
3. The reply is sent back. Orders and bookings waiting for confirmation come with **Confirm / Change** buttons.

## Permanent access token
1. **Business settings → Users → System users → Add** (role *Employee* is enough).
2. **Assign assets** to it: the Meta app (*Develop app*), the **WhatsApp account** (*Everything*) and the **Messaging account** (*Everything*, under *Accounts → Messaging accounts → Assign people*). Without the Messaging account, sending fails with `(#10) Viewer cannot access the provided Paid Message Account`.
3. **Generate token** for the system user: pick the app, expiry **Never**, and the permissions `whatsapp_business_messaging` + `whatsapp_business_management`.
4. Paste it in **Settings → WhatsApp connection → Change details** and connect again.

## Rules Sahla follows
- **Human mode:** when a conversation is handed off, or taken over from the Inbox, customer messages are stored but the bot stays silent.
- **24-hour window:** free-form messages can only be sent within 24 hours of the customer's last message. Outside that window, Meta only allows approved **templates**.
- **Voice notes and images:** the bot politely asks for text (speech-to-text is planned).
- **Privacy:** customer phone numbers and message text never go to the logs.

## Troubleshooting
| Symptom | Fix |
|---|---|
| "Verify and save" fails | Is the tunnel running? Does the URL end in `/webhooks/whatsapp`? Does the verify token match? |
| Webhook returns 401 | `WHATSAPP_APP_SECRET` is wrong, or the backend wasn't restarted after changing it. |
| Nothing happens after a message | Is the app **published**? Was the number connected (or re-verified) in Settings, so the account is subscribed to the app? Locally: are the worker and Redis running? Are you added as a test recipient? |
| Status shows "Saved but not verified" | The token expired (temporary tokens last 24h) or the Phone number ID is wrong. |
