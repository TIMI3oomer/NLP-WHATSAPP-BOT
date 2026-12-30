# #16 WhatsApp FAQ bot: recording script

The brief asks for **Twilio** (form fields Body/From, TwiML reply on `/whatsapp-webhook`). The doctor's video uses the
**Meta WhatsApp Cloud API** instead. The app now has both routes, with the same SQLite + Whoosh brain behind them.
Use Twilio for the recording (it follows the brief and is much quicker to set up). Meta is optional, steps below.

## Run and test locally
```
cd hw16_whatsapp_faq
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python test_app.py          → "All tests passed" and "Meta route tests passed"
uvicorn app:app --reload    → http://127.0.0.1:8000 shows {"status":"ok","faqs":12}
```
FAQs are in `faqs.csv` (question,answer). Edit it to change answers; no code change.

## Deploy (Twilio route)
1. Push to GitHub (no secrets in the code).
2. Render → New Web Service → the repo. Build `pip install -r requirements.txt`,
   start `uvicorn app:app --host 0.0.0.0 --port $PORT`. Open `https://<app>.onrender.com/` → `{"status":"ok","faqs":12}`.
3. Twilio → Messaging → Try it out → Send a WhatsApp message. From your phone send `join <code>` to the sandbox number.
   Sandbox settings → "When a message comes in" = `https://<app>.onrender.com/whatsapp-webhook`, POST, Save.
4. Open the Render URL a minute before recording (the free plan sleeps).

## Optional: Meta Cloud API route (what the doctor showed)
Meta for Developers → create app → WhatsApp use case → API Setup gives a test number, a token and a "Phone number ID".
On Render → Environment add `META_TOKEN`, `META_PHONE_ID`, `META_VERIFY_TOKEN` (any word, e.g. clinic-verify).
Webhook callback URL `https://<app>.onrender.com/meta-webhook`, verify token = the same word, subscribe to **messages**.
Privacy policy URL (needed to publish) = `https://<app>.onrender.com/privacy`. Never put the token in GitHub.

## What to say (about 1 minute)
"This is a WhatsApp FAQ bot for Al-Shifa Clinic. Twelve questions and answers come from faqs.csv into a SQLite table,
and at startup they are indexed with Whoosh. When I send a WhatsApp message, Twilio posts it to my FastAPI endpoint
/whatsapp-webhook as form fields, Body and From. The bot searches the index with an OR query, so any word can match.
If the best score passes the threshold it answers, otherwise it sends a fallback with example questions. The reply is
TwiML built with MessagingResponse. The code is on GitHub, it runs on Render, and this is a real message from my phone.
The same app also has a /meta-webhook route for Meta's Cloud API, which receives JSON and replies through the Graph API."

## Show
GitHub repo → Render (Live + the `/` page) → Twilio sandbox setting → your phone:

| Send | Expected reply |
|---|---|
| متى مواعيد الدوام؟ | العيادة مفتوحة من السبت إلى الخميس، 8 صباحًا – 8 مساءً. الجمعة مغلق. |
| بدي احجز موعد | للحجز أرسل: اسمك + التخصص + اليوم المناسب… |
| كم سعر الكشفية | الكشفية العامة 50 شيكل، والأخصائي 100 شيكل. |
| do you accept insurance? | نتعامل مع التأمين الحكومي وشركات… |
| وين موقع العيادة | العيادة في الخليل – شارع عين سارة… |
| شو صار بالمباراة امبارح | عذرًا، لم أجد جوابًا لسؤالك 🙏 جرّب مثلًا: متى مواعيد الدوام؟ … |
Then the Render **Logs** tab: each message appears as `whatsapp:+970…: '…' -> '…'`.
Note: "مرحبا" alone has no FAQ, so it gets the fallback. Start with "متى مواعيد الدوام؟".
