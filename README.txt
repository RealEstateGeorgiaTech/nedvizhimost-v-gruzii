Built site lives in site/. Do not edit it by hand.

Edit content:  build.py (and content/ in nedvizhimost-v-gruzii), then run: python3 build.py
Settings:      config.json
  launch               false = noindex and a draft bar. true = indexable. Needs operator and contact_email.
  operator, address, contact_email   shown on the contact, about and privacy pages
  gtm_id               GTM-XXXXXXX. Turns on Tag Manager, consent mode and the cookie bar
  google_verification, yandex_verification, bing_verification   optional meta tags; DNS also works

Hosting: Railway runs "npm start" (server.js): static files, /healthz, redirects.json (301s from old domains) and /api/lead.
Lead form: set CF_ACCOUNT_ID, CF_EMAIL_TOKEN and LEAD_TO (Cloudflare email), or LEAD_WEBHOOK_URL, or TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID, in Railway. Until then the form tells visitors it failed.

Events pushed to dataLayer: lead_submit, contact_click, consent_granted. In GTM, fire Yandex Metrica on consent_granted.
