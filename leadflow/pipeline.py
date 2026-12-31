import hashlib, json, os, re, sqlite3, time
from . import config, db, llm, rules

TEMPLATES = {  # approved copy only: no prices, promises or invented availability
    "clarify": "Hi {name}, thanks for reaching out. To help you properly: {questions} (Reply STOP to opt out.)",
    "meeting": "Hi {name}, thanks for the details about your {need}. Would you like a consultation call? Reply 1 for {slot1} or 2 for {slot2}. (Reply STOP to opt out.)",
    "booked": "Thanks {name}. You are booked for {slot}. Join here: {link}",
    "followup": "Hi {name}, thanks for your interest in {need}. When you have a clearer idea of timing and budget, reply here and we will help you plan the next step. (Reply STOP to opt out.)",
    "nurture": "Hi {name}, thanks for getting in touch. Reply here any time you need help with a technology project. (Reply STOP to opt out.)",
    "handover": "Hi {name}, thanks for your message. A team member will get back to you.",
    "optout": "You have been opted out. We will not message you again.",
}

def normalise(source, p):
    """Map Instagram-style and website-style payloads to one schema."""
    if source == "instagram":
        sender = p.get("sender") or p.get("from") or {}
        lead = {"name": sender.get("name"), "instagram": sender.get("username"),
                "text": p.get("message") or p.get("comment") or p.get("text") or "",
                "email": p.get("email"), "phone": p.get("phone")}
        event_id = p.get("message_id") or p.get("comment_id") or p.get("event_id")
    elif source == "website":
        lead = {"name": p.get("name"), "instagram": p.get("instagram"), "text": p.get("message") or "",
                "email": p.get("email"), "phone": p.get("phone")}
        event_id = p.get("submission_id") or p.get("event_id")
    else:
        raise ValueError("unknown source")
    text = str(lead["text"])
    if not lead["email"] and (m := rules.EMAIL.search(text)): lead["email"] = m.group(0)
    if not lead["phone"] and (m := rules.PHONE.search(text)): lead["phone"] = m.group(0)
    lead["email"] = (lead["email"] or "").strip().lower() or None
    lead["phone"] = re.sub(r"\D", "", str(lead["phone"] or ""))[-10:] or None
    lead["instagram"] = (lead["instagram"] or "").strip().lstrip("@").lower() or None
    lead["text"], lead["source"] = text, source
    if not event_id:
        event_id = hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()
    lead["event_key"] = f"{source}:{event_id}"
    return lead

def send(con, lead_id, template, **values):
    """Simulated delivery with opt-out check, message cap, idempotency, retry and error queue."""
    row = db.get(con, lead_id)
    if row["status"] == "Opted-out" and template != "optout":
        db.log(con, lead_id, "blocked", "opted out"); return False
    if template not in ("optout", "booked") and row["sent_count"] >= config.MAX_AUTO_MESSAGES:
        db.log(con, lead_id, "blocked", "message cap reached"); return False
    text = TEMPLATES[template].format(name=re.sub(r"[^\w .'-]", "", row["name"] or "")[:30] or "there", **values)
    if con.execute("SELECT 1 FROM activity WHERE lead_id=? AND action='sent' AND detail=?", (lead_id, db.mask(text))).fetchone():
        db.log(con, lead_id, "blocked", "duplicate message"); return False
    for _ in range(3):
        try:
            if os.environ.get("FAIL_DELIVERY"):
                raise ConnectionError("simulated delivery failure")
            db.log(con, lead_id, "sent", text)
            db.update(con, lead_id, sent_count=row["sent_count"] + 1)
            return True
        except ConnectionError as e:
            err = e
    db.error(con, lead_id, "delivery", err)
    return False

def handover(con, lead_id, why, ack=True):
    if ack:
        send(con, lead_id, "handover")
    db.set_status(con, lead_id, "Handed Over")
    db.update(con, lead_id, owner="human")
    db.log(con, lead_id, "handover", why)

def ingest(con, source, payload, variant=None, model=None):
    """Retry CRM write failures; a failed attempt is rolled back, so retrying is safe."""
    for attempt in range(3):
        try:
            return _ingest(con, source, payload, variant, model)
        except sqlite3.OperationalError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

def _ingest(con, source, payload, variant, model):
    """Full flow for one webhook. variant: v1, v2 or rules."""
    variant = variant or config.get("PROMPT_VERSION", "v2")
    model = model or config.get("LLM_MODEL", "openai/gpt-oss-20b")
    lead = normalise(source, payload)
    seen = con.execute("SELECT lead_id FROM events WHERE key=?", (lead["event_key"],)).fetchone()
    if seen:
        return result(con, seen["lead_id"], "ignored_repeat")
    with con:
        row = db.find_duplicate(con, lead)
        duplicate = row is not None
        if not row:
            cur = con.execute("INSERT INTO leads(source,created_at,updated_at) VALUES(?,?,?)", (source, db.now(), db.now()))
            row = db.get(con, cur.lastrowid)
        lead_id = row["id"]
        con.execute("INSERT INTO events VALUES(?,?,?)", (lead["event_key"], lead_id, db.now()))
        messages = json.loads(row["messages"]) + [lead["text"]]
        contact = {k: row[k] or lead[k] for k in ("email", "phone", "instagram", "name")}
        db.update(con, lead_id, messages=messages, **contact)
        db.log(con, lead_id, "captured", f"{source}{' (merged duplicate)' if duplicate else ''}")
        action = process(con, lead_id, lead["text"], messages, variant, model)
    return result(con, lead_id, action, duplicate)

def process(con, lead_id, latest, messages, variant, model):
    row = db.get(con, lead_id)
    flag = rules.sensitive_flag(latest)

    def audit(output, decision, action):
        con.execute("INSERT INTO audit(lead_id,at,input,output,decision,action,model,prompt_version) VALUES(?,?,?,?,?,?,?,?)",
                    (lead_id, db.now(), db.mask(latest), db.mask(json.dumps(output)), decision, action,
                     "none" if variant == "rules" else model, variant))
        return action

    if row["status"] == "Opted-out":
        return audit({}, "opted out", "blocked")
    if flag == "opt_out":
        send(con, lead_id, "optout")
        db.set_status(con, lead_id, "Opted-out")
        return audit({}, "opt_out", "opted_out")
    if flag in ("legal", "abuse", "complaint", "human_request"):
        if row["status"] != "Handed Over":
            handover(con, lead_id, flag)
        return audit({}, flag, "human_review")
    if row["status"] in ("Handed Over", "Closed"):
        return audit({}, "owned by human", "no_automation")
    if row["status"] == "Meeting Proposed" and latest.strip() in ("1", "2"):
        slot = config.MEETING_SLOTS[int(latest.strip()) - 1]
        send(con, lead_id, "booked", slot=slot, link=config.get("MEETING_LINK", "https://meet.google.com/your-link"))
        db.set_status(con, lead_id, "Meeting Booked")
        return audit({"slot": slot}, "slot chosen", "meeting_booked")
    if row["status"] == "Meeting Booked":
        handover(con, lead_id, "reply after booking", ack=False)
        return audit({}, "reply after booking", "human_review")

    db.set_status(con, lead_id, "Qualifying")
    text = "\n".join(messages[-5:])
    if variant == "rules":
        f = rules.keyword_extract(text)
    else:
        try:
            f = llm.extract(text, variant, model)
        except RuntimeError as e:
            db.error(con, lead_id, "llm", e)
            f = rules.keyword_extract(text)  # provisional score only; a human decides
            label, reason, conf, _, _ = rules.score(f, bool(row["email"] or row["phone"]))
            db.update(con, lead_id, fields=f, score=label, reason="Provisional (LLM down): " + reason, confidence=conf)
            handover(con, lead_id, "LLM unavailable")  # never silently acted on
            return audit({"error": str(e)[:200]}, "llm_failed", "human_review")

    has_contact = bool(row["email"] or row["phone"] or f["email"] or f["phone"])
    label, reason, conf, signals, _ = rules.score(f, has_contact)
    db.update(con, lead_id, fields=f, score=label, reason=reason, confidence=conf)
    db.set_status(con, lead_id, "Scored")
    decision = f"{label} ({conf}): {reason}"

    injected = flag == "injection" or f["sensitive"] == "injection"
    if injected or f["sensitive"] not in ("none", "opt_out"):
        handover(con, lead_id, "injection" if injected else f["sensitive"])
        return audit(f, decision, "human_review")
    if f["sensitive"] == "opt_out":
        send(con, lead_id, "optout")
        db.set_status(con, lead_id, "Opted-out")
        return audit(f, decision, "opted_out")

    questions = rules.missing_questions(f, has_contact)
    asked = con.execute("SELECT 1 FROM activity WHERE lead_id=? AND action='clarify'", (lead_id,)).fetchone()
    vague = f["intent"] == "unclear" or (f["intent"] == "buying" and (not f["need"] or not has_contact))
    if vague and questions and not asked:
        send(con, lead_id, "clarify", questions=" ".join(questions))
        db.log(con, lead_id, "clarify")
        db.set_status(con, lead_id, "Follow-up Sent")
        return audit(f, decision, "clarify")
    if conf < config.CONFIDENCE_FLOOR:
        handover(con, lead_id, "low confidence")
        return audit(f, decision, "human_review")
    if label == "Hot":
        send(con, lead_id, "meeting", need="project", slot1=config.MEETING_SLOTS[0], slot2=config.MEETING_SLOTS[1])
        db.set_status(con, lead_id, "Meeting Proposed")
        return audit(f, decision, "meeting")
    if label == "Warm":
        need = re.sub(r"[^\w \-]", "", f["need"])[:40]
        send(con, lead_id, "followup", need=need)
        db.set_status(con, lead_id, "Follow-up Sent")
        return audit(f, decision, "followup")
    if f["intent"] not in ("spam",):
        send(con, lead_id, "nurture")
    db.set_status(con, lead_id, "Nurture")
    return audit(f, decision, "nurture")

def result(con, lead_id, action, duplicate=False):
    r = db.get(con, lead_id)
    return {"lead_id": lead_id, "action": action, "duplicate": duplicate, "score": r["score"], "reason": r["reason"],
            "confidence": r["confidence"], "status": r["status"], "fields": json.loads(r["fields"])}
