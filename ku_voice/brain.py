"""One call, one playbook step at a time. The spoken line comes from the playbook."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .playbooks import Node, Playbook, find_playbook
from .safety import hazard_line, screen

YES_WORDS = {"yes", "haan", "han", "ha", "ji", "theek", "ok", "okay", "done", "हाँ", "हां", "जी", "ठीक"}
NO_WORDS = {"no", "nahi", "nahin", "नहीं", "ना"}
YES_PHRASES = ("ho gaya", "kar liya", "हो गया", "कर लिया")

TICKET_HI = "Maine aapki complaint note kar li hai. Reference {ref}. RentBasket ki Ku aapko WhatsApp par poori details bhejegi."
TICKET_EN = "I have noted your complaint. Reference {ref}. RentBasket's Ku will send the full details on WhatsApp."
ASK_PRODUCT_HI = "Namaste, main RentBasket ki Ku bol rahi hoon. Kaunsi cheez mein problem hai — AC, fridge, washing machine, microwave, purifier, ya furniture?"
ASK_PRODUCT_EN = "Hello, this is Ku from RentBasket. Which item has the problem — AC, fridge, washing machine, microwave, purifier, or furniture?"
AGAIN_HI = "Maaf kijiye, main samajh nahi paayi. "
AGAIN_EN = "Sorry, I did not catch that. "


def detect_language(text: str, previous: str = "hi") -> str:
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    letters = re.findall(r"[A-Za-z]", text)
    hindi_bits = ("hai", "nahi", "kya", "mera", "meri", "kar", "raha", "rahi", "hoon")
    low = text.lower()
    if any(bit in low for bit in hindi_bits):
        return "hi"
    # A short reply such as "fridge" or "ok bye" should not flip the call's language.
    if letters and len(letters) <= 8:
        return previous
    if letters:
        return "en"
    return previous


def is_goodbye(text: str) -> bool:
    low = f" {text.lower()} "
    phrases = (" bye", "goodbye", "alvida", "that's all", "thats all", "bas itna", "thank you", "thanks", "shukriya", "dhanyavad")
    return any(phrase in low for phrase in phrases)


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9\u0900-\u097F]+", text.lower()) if len(t) > 2}


def _said_yes(text: str) -> bool:
    low = text.lower()
    if any(phrase in low for phrase in YES_PHRASES):
        return True
    return any(word in YES_WORDS for word in re.findall(r"[a-z0-9\u0900-\u097F]+", low))


def _said_no(text: str) -> bool:
    return any(word in NO_WORDS for word in re.findall(r"[a-z0-9\u0900-\u097F]+", text.lower()))


def _label_phrases(label: str) -> list[str]:
    phrases = []
    for chunk in re.findall(r"\((.*?)\)", label):
        phrases.extend(part.strip().lower() for part in chunk.split(",") if len(part.strip()) > 3)
    return phrases


def choose_outcome(node: Node, text: str) -> str | None:
    said_no = _said_no(text)
    said_yes = _said_yes(text) and not said_no
    outcomes = list(node.outcomes.values())
    yes_outs = [o for o in outcomes if o.label.lower().startswith("yes")]
    no_outs = [o for o in outcomes if o.label.lower().startswith("no")]
    not_outs = [o for o in outcomes if o.label.lower().startswith("not ")]
    if said_yes and len(yes_outs) == 1 and not any(p in text.lower() for o in outcomes for p in _label_phrases(o.label)):
        return yes_outs[0].name
    # "done" / "ho gaya" on a step that is waiting for the customer to finish it.
    if said_yes and "done" in node.outcomes and "fixed" not in node.outcomes:
        return "done"
    if said_no and not said_yes:
        if len(no_outs) == 1:
            return no_outs[0].name
        if len(not_outs) == 1 and len(outcomes) <= 3:
            return not_outs[0].name

    low = text.lower()
    words = _tokens(text)
    scored: list[tuple[int, str]] = []
    for outcome in outcomes:
        label = outcome.label.lower()
        score = len(words & _tokens(outcome.label + " " + outcome.name.replace("_", " ")))
        for phrase in _label_phrases(outcome.label):
            if phrase in low:
                score += 5
        if outcome.name.replace("_", " ") in low:
            score += 2
        scored.append((score, outcome.name))
    scored.sort(reverse=True)
    if not scored or scored[0][0] <= 0:
        return None
    if len(scored) > 1 and scored[0][0] == scored[1][0]:
        return None
    return scored[0][1]


@dataclass
class Call:
    id: str
    language: str = "hi"
    phone: str = ""
    customer_name: str = ""
    playbook_id: str | None = None
    node_id: str | None = None
    reference: str = ""
    outcome: str = "in_progress"
    hazard: str | None = None
    issue: str = ""
    product: str = ""
    product_id: str = ""
    steps: list[dict] = field(default_factory=list)
    transcript: list[dict] = field(default_factory=list)
    misses: int = 0
    closed: bool = False


class Brain:
    def __init__(self, books: dict[str, Playbook], safety: dict):
        self.books = books
        self.safety = safety
        self._seq = 1000

    def start(self, call_id: str, phone: str = "", name: str = "") -> tuple[Call, str]:
        call = Call(id=call_id, phone=phone, customer_name=name)
        line = ASK_PRODUCT_HI
        call.transcript.append({"role": "ku", "text": line})
        return call, line

    def turn(self, call: Call, text: str) -> str:
        text = (text or "").strip()
        call.transcript.append({"role": "customer", "text": text})
        if text:
            call.language = detect_language(text, call.language)
        if call.closed:
            line = self._goodbye(call) if is_goodbye(text) else self._closed_line(call)
            call.transcript.append({"role": "ku", "text": line})
            return line
        hazard = screen(text, self.safety)
        if hazard:
            return self._hazard(call, hazard)
        if not call.playbook_id:
            book = find_playbook(self.books, text)
            if not book:
                call.misses += 1
                if call.misses >= 2:
                    return self._handoff(call, "Could not identify the rented item")
                line = ASK_PRODUCT_HI if call.language == "hi" else ASK_PRODUCT_EN
                call.transcript.append({"role": "ku", "text": line})
                return line
            call.playbook_id = book.id
            call.product = book.appliance
            call.node_id = book.entry
            # The same sentence may already name the problem.
            picked = choose_outcome(book.nodes[book.entry], text)
            if picked:
                return self._apply(call, book, picked, text)
            line = self._speak(book.nodes[book.entry], call.language)
            call.transcript.append({"role": "ku", "text": line})
            return line
        book = self.books[call.playbook_id]
        node = book.nodes[call.node_id]
        picked = choose_outcome(node, text)
        if not picked:
            call.misses += 1
            if call.misses >= 2:
                return self._handoff(call, "Could not match the answer")
            prefix = AGAIN_HI if call.language == "hi" else AGAIN_EN
            line = prefix + self._speak(node, call.language)
            call.transcript.append({"role": "ku", "text": line})
            return line
        call.misses = 0
        return self._apply(call, book, picked, text)

    def _apply(self, call: Call, book: Playbook, outcome_name: str, text: str) -> str:
        node = book.nodes[call.node_id]
        outcome = node.outcomes[outcome_name]
        call.steps.append({"step": node.id, "answer": outcome.label, "heard": text})
        if not call.issue:
            call.issue = outcome.label
        if outcome.hazard:
            return self._hazard(call, outcome.hazard)
        call.node_id = outcome.next
        nxt = book.nodes[call.node_id]
        if nxt.kind in {"escalate", "resolve", "followup", "end"} or not nxt.outcomes:
            return self._finish(call, nxt)
        line = self._speak(nxt, call.language)
        call.transcript.append({"role": "ku", "text": line})
        return line

    def _finish(self, call: Call, node: Node) -> str:
        self._seq += 1
        call.reference = f"KU-{self._seq}"
        if node.kind == "resolve":
            call.outcome = "fixed_on_call"
        elif node.kind == "followup":
            call.outcome = "self_fix_whatsapp"
        else:
            call.outcome = "ticket"
        call.closed = True
        spoken = self._speak(node, call.language)
        if not spoken:
            spoken = (TICKET_HI if call.language == "hi" else TICKET_EN).format(ref=call.reference)
        elif call.reference not in spoken:
            spoken = spoken + " " + (TICKET_HI if call.language == "hi" else TICKET_EN).format(ref=call.reference)
        call.transcript.append({"role": "ku", "text": spoken})
        return spoken

    def _hazard(self, call: Call, kind: str) -> str:
        self._seq += 1
        call.reference = f"KU-{self._seq}"
        call.hazard = kind
        call.outcome = "urgent"
        call.closed = True
        call.issue = call.issue or kind
        line = hazard_line(self.safety, kind, call.language)
        call.transcript.append({"role": "ku", "text": line})
        return line

    def _handoff(self, call: Call, reason: str) -> str:
        self._seq += 1
        call.reference = f"KU-{self._seq}"
        call.outcome = "ticket"
        call.closed = True
        call.issue = call.issue or reason
        line = (TICKET_HI if call.language == "hi" else TICKET_EN).format(ref=call.reference)
        call.transcript.append({"role": "ku", "text": line})
        return line

    def _speak(self, node: Node, language: str) -> str:
        return node.say_hi if language == "hi" and node.say_hi else (node.say_en or node.say_hi)

    def _goodbye(self, call: Call) -> str:
        name = call.customer_name.strip()
        if call.language == "en":
            hello = f"Thank you, {name}." if name else "Thank you."
            return f"{hello} I will send the call summary on WhatsApp. Always happy to serve."
        hello = f"Shukriya, {name}." if name else "Shukriya."
        return f"{hello} Call ka summary WhatsApp par bhej dungi. Always happy to serve."

    def _closed_line(self, call: Call) -> str:
        if call.language == "en":
            return f"This call is finished. Reference {call.reference}. The summary will come on WhatsApp."
        return f"Ye call ho chuki hai. Reference {call.reference}. Summary WhatsApp par aa jayega."
