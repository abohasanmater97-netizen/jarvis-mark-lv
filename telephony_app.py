"""Separate Twilio webhook service. It has no tools or dashboard access."""
import os

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import VoiceResponse

from core.telephone import (
    CALLBACK_PROMPT, CALLER_GOODBYE, CALL_SID, call_mode, configured,
    incoming_greeting, keep_note, public_origin,
)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


async def signed_form(request, *, inbound=True):
    base = public_origin()
    account = configured()
    if not account or not base:
        raise HTTPException(503, "Phone endpoint unavailable.")
    if not request.headers.get("X-Twilio-Signature"):
        raise HTTPException(403, "Invalid signature.")
    body = await request.form()
    url = base + request.url.path
    if request.url.query:
        url += "?" + request.url.query
    sid, token, sender = account
    validator = RequestValidator(token)
    if (not validator.validate(url, body, request.headers["X-Twilio-Signature"])
            or body.get("AccountSid") != sid or body.get("To" if inbound else "From") != sender
            or not CALL_SID.fullmatch(str(body.get("CallSid", "")))):
        raise HTTPException(403, "Invalid call.")
    return body, base


def gather(twiml, url, prompt):
    language = os.getenv("MARK_LV_TWILIO_LANGUAGE", "en-GB")
    collector = twiml.gather(input="speech", action=url, method="POST", speech_timeout="2", timeout=7,
                             language=language)
    # The call is explicitly disclosed as AI and transcribed before this speech input begins.
    collector.say(prompt, language=language)
    twiml.say("I didn't hear a response. Goodbye.", language=language)
    twiml.hangup()


@app.post("/phone/incoming")
async def incoming(request: Request):
    _, base = await signed_form(request)
    twiml = VoiceResponse()
    mode = await run_in_threadpool(call_mode)
    if mode == "available":
        twiml.reject()
    else:
        gather(twiml, base + "/phone/note/1", incoming_greeting(mode))
    return Response(str(twiml), media_type="application/xml")


@app.post("/phone/reply")
async def reply(request: Request):
    body, _ = await signed_form(request, inbound=False)
    transcript = str(body.get("SpeechResult", "")).strip()
    if transcript:
        await run_in_threadpool(keep_note, body["CallSid"], str(body.get("To", "Unknown")), 1, transcript)
    twiml = VoiceResponse()
    twiml.say("Thank you. Goodbye.", language=os.getenv("MARK_LV_TWILIO_LANGUAGE", "en-GB"))
    twiml.hangup()
    return Response(str(twiml), media_type="application/xml")


@app.post("/phone/note/{turn}")
async def note(turn: int, request: Request):
    body, base = await signed_form(request)
    if turn not in {1, 2}:
        raise HTTPException(404)
    transcript = str(body.get("SpeechResult", "")).strip()
    twiml = VoiceResponse()
    language = os.getenv("MARK_LV_TWILIO_LANGUAGE", "en-GB")
    if transcript:
        await run_in_threadpool(keep_note, body["CallSid"], str(body.get("From", "Unknown")),
                                turn, transcript)
    if turn == 1 and transcript:
        gather(twiml, base + "/phone/note/2", CALLBACK_PROMPT)
    else:
        twiml.say(CALLER_GOODBYE if transcript else "Goodbye.", language=language)
        twiml.hangup()
    return Response(str(twiml), media_type="application/xml")
