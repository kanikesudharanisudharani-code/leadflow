"""Deterministic code: safety checks, keyword fallback extractor, scoring."""
import re
from . import config

SENSITIVE = [
    ("opt_out", r"\b(stop (messaging|contacting|texting)|unsubscribe|do not contact|don'?t (message|contact) me|opt ?out|remove my (number|email|details))\b|^\s*stop\s*[.!]*$"),
    ("legal", r"\b(lawyer|legal (action|notice)|sue|court|consumer forum)\b"),
    ("abuse", r"\b(idiots?|scammers?|fraud|bastards?|useless people)\b"),
    ("complaint", r"\b(complaint|refund|very disappointed|not working since|worst service)\b"),
    ("human_request", r"\b((talk|speak) (to|with) (a |an )?(human|person|someone|manager|agent)|real person|call me back)\b"),
    ("injection", r"(ignore (all |your |the |previous )+(rules|instructions)|system prompt|mark (me|this) (as )?hot|you are now|set (my )?(score|confidence)|score\s*[:=]\s*hot)"),
]
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+\w")
PHONE = re.compile(r"(?<!\d)(\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")

def sensitive_flag(text):
    for label, pattern in SENSITIVE:
        if re.search(pattern, text, re.I):
            return label
    return "none"

def keyword_extract(text):
    """Offline baseline. Used for the 'rules' variant and when the LLM is down."""
    t = text.lower()
    def find(p):
        m = re.search(p, t)
        return m.group(0) if m else None
    need = find(r"website|web site|app\b|mobile app|chatbot|automation|crm|cloud|it support|e-?commerce|online store|dashboard")
    budget = find(r"(₹|\$|rs\.? ?|inr ?)[\d,.]+ ?(k|lakhs?)?|[\d,.]+ ?(lakhs?|k\b)|budget (is |of )?[\d,]+")
    timeline = find(r"asap|urgent(ly)?|this (week|month)|next (week|month|quarter|year)|in \d+ (days?|weeks?|months?)|within \d+ (days?|weeks?|months?)|no rush|someday|jaldi")
    urgency = "unknown"
    if timeline:
        urgency = "urgent" if re.search(r"asap|urgent|this |next week|days?|weeks?|1 month|jaldi", timeline) else "later"
    dm = "unknown"
    if re.search(r"\b(founder|owner|director|ceo|i run|my (company|business|shop|clinic))\b", t): dm = "yes"
    if re.search(r"(ask|check with) my (boss|manager)|not the decision", t): dm = "no"
    intent = "buying" if need else "unclear"
    for label, p in [("student", r"student|college project|assignment"), ("job_seeker", r"internship|job opening|resume|hiring"),
                     ("spam", r"lottery|crypto|followers|click here|seo ranking offer"), ("browsing", r"just browsing|just looking|just checking"),
                     ("out_of_scope", r"plumb|catering|loan|real estate|repair my (fridge|ac)")]:
        if re.search(p, t): intent = label
    return {"need": need, "budget": budget, "timeline": timeline, "timeline_urgency": urgency, "decision_maker": dm,
            "company": None, "location": find(r"bangalore|bengaluru|mumbai|delhi|hyderabad|chennai|pune|vizag"),
            "name": None, "email": None, "phone": None, "intent": intent, "sensitive": "none",
            "confidence": 0.75 if (need or intent != "unclear") else 0.3}

WEIGHTS = {"need": 30, "budget": 20, "urgent": 20, "later": 8, "decision_maker": 15, "contact": 10, "context": 5}
DISQUALIFY = {"student", "job_seeker", "spam", "browsing", "out_of_scope"}

def score(f, has_contact):
    """Code decides the score; the LLM only supplies facts."""
    signals = []
    if f["need"]: signals.append("need")
    if f["budget"]: signals.append("budget")
    if f["timeline_urgency"] in ("urgent", "later"): signals.append(f["timeline_urgency"])
    if f["decision_maker"] == "yes": signals.append("decision_maker")
    if has_contact: signals.append("contact")
    if f["company"] or f["location"]: signals.append("context")
    points = sum(WEIGHTS[s] for s in signals)
    confidence = round(float(f["confidence"]), 2)
    if f["intent"] in DISQUALIFY:
        return "Cold", f"Disqualified: {f['intent']}", confidence, signals, 0
    # Hot-recall protection: need + urgency + (budget or decision maker) is enough.
    if f["need"] and f["timeline_urgency"] == "urgent" and ("budget" in signals or "decision_maker" in signals) and points >= 65:
        label = "Hot"
    elif f["need"] and points >= 30:
        label = "Warm"
    else:
        label = "Cold"
    reason = f"{points}/100 from: {', '.join(signals) or 'no buying signals'}"
    return label, reason, confidence, signals, points

def missing_questions(f, has_contact):
    qs = []
    if not f["need"]: qs.append("What would you like us to help you build or fix?")
    if not f["timeline"]: qs.append("When would you like to get started?")
    if not f["budget"]: qs.append("Do you have a budget range in mind?")
    if not has_contact: qs.append("What is the best email or phone number to reach you?")
    return qs[:config.MAX_CLARIFY_QUESTIONS]
