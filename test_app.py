"""python test_app.py : sends form data exactly like Twilio (Code 16.7)"""
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)
for body in ["متى مواعيد الدوام؟", "بدي احجز موعد", "كم سعر الكشفية", "do you accept insurance?",
             "وين موقع العيادة", "شو صار بالمباراة امبارح"]:
    r = client.post("/whatsapp-webhook", data={"Body": body, "From": "whatsapp:+970599000000"})
    assert r.status_code == 200 and "<Message>" in r.text
    print(body, "->", r.text.split("<Message>")[1].split("</Message>")[0][:70])
print("All tests passed")

# ---- Meta Cloud API route (mocked: no real token needed) ----
from unittest import mock
import app as app_module

r = client.get("/meta-webhook", params={"hub.mode": "subscribe", "hub.verify_token": app_module.META_VERIFY_TOKEN,
                                        "hub.challenge": "12345"})
assert r.status_code == 200 and r.text == "12345"
assert client.get("/meta-webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong"}).status_code == 403
update = {"entry": [{"changes": [{"value": {"messages": [
    {"from": "970599000000", "type": "text", "text": {"body": "كم سعر الكشفية"}}]}}]}]}
with mock.patch.object(app_module.requests, "post") as fake_post:
    r = client.post("/meta-webhook", json=update)
    assert r.status_code == 200
    sent = fake_post.call_args.kwargs["json"]
    assert sent["to"] == "970599000000" and "50 شيكل" in sent["text"]["body"]
    print("meta: كم سعر الكشفية ->", sent["text"]["body"])
assert client.get("/").json()["status"] == "ok"
assert client.get("/privacy").status_code == 200
print("Meta route tests passed")
