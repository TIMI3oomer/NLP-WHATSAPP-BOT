# NLP Assignment #16: WhatsApp FAQ bot (Twilio + FastAPI + SQLite + Whoosh, on Render)

> **Updated 30-12 after the doctor's demo video:** the doctor used Meta's WhatsApp Cloud API; the brief asks for Twilio. The app now has both: `/whatsapp-webhook` (Twilio, form + TwiML) and `/meta-webhook` (Meta, JSON in, reply through the Graph API with `META_TOKEN`/`META_PHONE_ID`/`META_VERIFY_TOKEN` env vars), plus `/privacy`. FAQs moved to `faqs.csv`, `/` returns `{"status":"ok","faqs":12}`, the fallback suggests example questions. Recording script: RECORDING.md.


**Brief (Ch. 16 §9):** a WhatsApp FAQ bot for a business. At least 10 FAQs in a SQLite table, best match with Whoosh
(§4), the reply wrapped in TwiML with `MessagingResponse`, a FastAPI `/whatsapp-webhook` endpoint that reads Twilio's
form fields `Body` and `From`. Push to GitHub, deploy on Render, register the URL in the Twilio WhatsApp Sandbox, and
confirm a real message from your phone gets the right reply.

Business: **Al-Shifa Clinic** (عيادة الشفاء), with 12 FAQs.

## The flow
```
Your phone (WhatsApp) ─► Twilio Sandbox ─POST form: Body=..., From=whatsapp:+970...─► https://<app>.onrender.com/whatsapp-webhook
                                                                                       │ find_answer(Body) via Whoosh
WhatsApp shows reply ◄── Twilio reads the TwiML <Response><Message>…</Message></Response> ◄┘
```
| Part | Code |
|---|---|
| `init_faq_db` creates the `faqs` table and inserts the 12 entries once; `get_faqs` reads them | 16.3 |
| `build_faq_index` puts the rows in an in-memory Whoosh index (`RamStorage`) | 16.4 |
| `find_answer` uses `QueryParser(..., group=OrGroup)`, so **any** word can match. Below score 1.5 it returns `None`, which becomes the fallback | 16.4 |
| The reply uses `MessagingResponse().message(answer)`, so Twilio gets valid XML, not JSON | 16.5 |
| `Body: str = Form(...)`. Twilio sends **form-encoded** data, unlike Telegram's JSON. This needs `python-multipart` | 16.6 |
| `test_app.py` posts with `data=` the way Twilio does | 16.7 |

Each FAQ's question field contains the Arabic and English ways people ask (e.g. "مواعيد الدوام ساعات العمل … opening
hours"). It's the cheapest way to give the search more words to match. Arabic text is normalized (أ→ا, ة→ه) on
both sides.

## Steps on your PC
1. `pip install -r requirements.txt`, then `python test_app.py` → "All tests passed".
2. **GitHub:** `git init`, `git add .`, `git commit -m "WhatsApp FAQ bot"`, then create the repo and `git push`
   (the same commands as #13).
3. **Render:** New → Web Service → the repo. Build: `pip install -r requirements.txt`.
   Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`. Open `https://<app>.onrender.com/` and you should see `"status": "running"`.
4. **Twilio:** make a free account → Messaging → Try it out → *Send a WhatsApp message*. From your phone, send the
   `join <code>` message it shows to the sandbox number. In **Sandbox settings → "When a message comes in"**, paste
   `https://<app>.onrender.com/whatsapp-webhook`, method **POST**, and save.
5. From your phone send "متى مواعيد الدوام؟" and you should get the hours. Take screenshots of the chat and the Render logs.
   Render's free plan sleeps, so the first message may take ~50 s or time out once. Send it again.
