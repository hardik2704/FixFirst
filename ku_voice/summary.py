"""Customer-facing call summary. Never names FixFirst or the post-sales bot."""

from __future__ import annotations

from .brain import Call

FORBIDDEN = ("fixfirst", "fix first", "post sales", "post-sales", "postsales")


def build_summary(call: Call) -> dict:
    name = call.customer_name or "Customer"
    product = _product_name(call.product, call.language)
    issue = _short_issue(call.issue) or "problem discussed on the call"
    ref = call.reference or "pending"
    product_id = call.product_id or "not available"
    result = _result_en(call) if call.language == "en" else _result_hi(call)
    message = (
        f"Hi {name}, I am Ku from Rentbasket, aapki personal WhatsApp agent.\n"
        f"\n"
        f"Aapki call ka summary:\n"
        f"Product: {product}\n"
        f"Product ID : {product_id}\n"
        f"Issue : {issue}\n"
        f"Result: {result}\n"
        f"Reference: {ref}\n"
        f"\n"
        f"Aur kuch ho, to issi WhatsApp par likh dijiye.\n"
        f"Always Happy to Serve!"
    )
    _assert_customer_safe(message)
    return {
        "kind": "voice_call_summary",
        "phone": call.phone,
        "customer_name": name,
        "language": call.language,
        "reference": ref,
        "product": product,
        "product_id": call.product_id,
        "issue": issue,
        "outcome": call.outcome,
        "hazard": call.hazard,
        "steps": call.steps,
        "message": message,
    }


PRODUCTS = {
    "ac": ("AC", "AC"),
    "fridge": ("fridge", "fridge"),
    "washer": ("washing machine", "washing machine"),
    "microwave": ("microwave", "microwave"),
    "water_purifier": ("water purifier", "water purifier"),
    "furniture": ("furniture", "furniture"),
}


def _product_name(product: str, language: str) -> str:
    pair = PRODUCTS.get(product)
    if not pair:
        return product or ("rented item" if language == "en" else "rented cheez")
    return pair[0] if language == "en" else pair[1]


def _short_issue(issue: str) -> str:
    text = (issue or "").strip()
    if "(" in text:
        text = text.split("(", 1)[0].strip()
    return text


def _result_hi(call: Call) -> str:
    return {
        "fixed_on_call": "Call par theek ho gaya.",
        "self_fix_whatsapp": "Steps WhatsApp par hain. Ho jaye to yahin bata dijiye.",
        "urgent": "Urgent complaint. Team jaldi call karegi.",
        "ticket": "Complaint note ho gayi hai. Team aapse contact karegi.",
    }.get(call.outcome, "Call complete.")


def _result_en(call: Call) -> str:
    return {
        "fixed_on_call": "Fixed on the call.",
        "self_fix_whatsapp": "The steps are on WhatsApp. Reply here when you are done.",
        "urgent": "Urgent complaint. The team will call you shortly.",
        "ticket": "Complaint noted. The team will contact you.",
    }.get(call.outcome, "Call complete.")


def _assert_customer_safe(message: str) -> None:
    low = message.lower()
    for word in FORBIDDEN:
        if word in low:
            raise ValueError(f"customer message contains internal name: {word}")
