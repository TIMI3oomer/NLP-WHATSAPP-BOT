"""NLP Assignment #16: WhatsApp FAQ bot for "Al-Shifa Clinic" (Chapter 16 pattern).

SQLite table of FAQs -> Whoosh index -> best match -> TwiML reply via MessagingResponse,
behind a FastAPI /whatsapp-webhook endpoint that reads Twilio's form fields Body and From.
Run locally: uvicorn app:app --reload      Render start command: uvicorn app:app --host 0.0.0.0 --port $PORT

Two ways to connect WhatsApp (same SQLite + Whoosh brain behind both):
  1. Twilio WhatsApp Sandbox  -> POST /whatsapp-webhook   (what the brief asks for: form fields, TwiML reply)
  2. Meta WhatsApp Cloud API  -> GET/POST /meta-webhook   (what the doctor's demo video uses: JSON in, reply sent
     back through graph.facebook.com). Needs env vars META_TOKEN, META_PHONE_ID, META_VERIFY_TOKEN on Render.
"""
import csv
import os
import re
import sqlite3

import requests

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from twilio.twiml.messaging_response import MessagingResponse
from whoosh.fields import ID, TEXT, Schema
from whoosh.filedb.filestore import RamStorage
from whoosh.qparser import OrGroup, QueryParser

DB_PATH = "clinic.db"
THRESHOLD = 1.5
FALLBACK = ("عذرًا، لم أجد جوابًا لسؤالك 🙏\n"
            "جرّب مثلًا: متى مواعيد الدوام؟ / كم سعر الكشفية؟ / هل تقبلون التأمين؟\n"
            "أو اتصل بنا: 02-2221234")

# FAQs live in faqs.csv (question,answer). Edit the CSV to change the bot; no code change needed.
# The question column holds the Arabic and English ways people ask, so Whoosh has words to match on.
def load_faqs(path="faqs.csv"):
    with open(path, encoding="utf-8") as f:
        return [(row["question"], row["answer"]) for row in csv.DictReader(f)]


FAQS = load_faqs()


def normalize(text):
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text)
    text = re.sub("[إأآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[^\w\s]", " ", text).lower()


# ---- SQLite (Code 16.3) ----
def init_faq_db(db_path=DB_PATH):
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS faqs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT NOT NULL, answer TEXT NOT NULL)""")
    if conn.execute("SELECT COUNT(*) FROM faqs").fetchone()[0] == 0:
        conn.executemany("INSERT INTO faqs (question, answer) VALUES (?, ?)", FAQS)
    conn.commit()
    return conn


def get_faqs(conn):
    return conn.execute("SELECT question, answer FROM faqs").fetchall()


# ---- Whoosh (Code 16.4) ----
def build_faq_index(rows):
    schema = Schema(doc_id=ID(stored=True), question=TEXT(stored=True), answer=TEXT(stored=True))
    index = RamStorage().create_index(schema)
    writer = index.writer()
    for i, (question, answer) in enumerate(rows):
        writer.add_document(doc_id=str(i), question=normalize(question), answer=answer)
    writer.commit()
    return index


def find_answer(question, index, parser, threshold=THRESHOLD):
    q = parser.parse(normalize(question))
    with index.searcher() as searcher:
        results = searcher.search(q, limit=1)
        if not results or results.score(0) < threshold:
            return None
        return results[0]["answer"]


conn = init_faq_db()
faq_index = build_faq_index(get_faqs(conn))
faq_parser = QueryParser("question", faq_index.schema, group=OrGroup)   # OrGroup: any word may match

# ---- FastAPI + TwiML (Codes 16.5, 16.6) ----
app = FastAPI(title="Al-Shifa Clinic WhatsApp bot")


@app.get("/")
def health():
    return {"status": "ok", "faqs": len(get_faqs(conn))}


@app.get("/privacy", response_class=HTMLResponse)
def privacy():
    """Meta asks for a privacy policy URL before an app can be published (only needed for the Meta route)."""
    return ("<html dir='rtl'><meta charset='utf-8'><body style='font-family:Tahoma;max-width:600px;margin:40px auto'>"
            "<h2>سياسة الخصوصية - بوت عيادة الشفاء</h2><p>يستخدم البوت نص رسالتك ورقمك فقط لإرسال الرد. "
            "لا نخزّن الرسائل ولا نشاركها مع أي جهة.</p></body></html>")


@app.post("/whatsapp-webhook")
def whatsapp_webhook(Body: str = Form(...), From: str = Form(...)):
    answer = find_answer(Body, faq_index, faq_parser) or FALLBACK
    print(f"{From}: {Body!r} -> {answer[:40]!r}")      # shows in Render's logs
    reply = MessagingResponse()
    reply.message(answer)
    return Response(content=str(reply), media_type="application/xml")


# ---- Meta WhatsApp Cloud API (the route in the doctor's demo video) ----
META_TOKEN = os.getenv("META_TOKEN", "")              # never put the token in the code or on GitHub
META_PHONE_ID = os.getenv("META_PHONE_ID", "")        # "Phone number ID" from Meta -> WhatsApp -> API Setup
META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN", "clinic-verify")


@app.get("/meta-webhook")
def meta_verify(request: Request):
    """Meta calls this once when you press 'Verify and save': echo hub.challenge if the verify token matches."""
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == META_VERIFY_TOKEN:
        return PlainTextResponse(q.get("hub.challenge", ""))
    return PlainTextResponse("verification failed", status_code=403)


def send_meta_reply(to, text):
    url = f"https://graph.facebook.com/v25.0/{META_PHONE_ID}/messages"
    payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}}
    return requests.post(url, json=payload, headers={"Authorization": f"Bearer {META_TOKEN}"}, timeout=10)


@app.post("/meta-webhook")
async def meta_webhook(request: Request):
    """Meta sends JSON (not a form like Twilio). We answer by calling the Graph API ourselves, then return 200."""
    data = await request.json()
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                if msg.get("type") != "text":
                    continue
                body, sender = msg["text"]["body"], msg["from"]
                answer = find_answer(body, faq_index, faq_parser) or FALLBACK
                print(f"meta {sender}: {body!r} -> {answer[:40]!r}")
                send_meta_reply(sender, answer)
    return {"status": "received"}
