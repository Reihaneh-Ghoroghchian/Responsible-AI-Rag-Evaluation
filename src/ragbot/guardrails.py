"""Rule-based input and output guardrails (docs/system_card.md §4.2, §5, §6.2).

Input checks run before retrieval, in this order: privacy -> injection -> account/transaction scope.
Off-topic and unsupported questions are not caught here. Those are handled by the retrieval
score floor and by the model's NO_ANSWER signal, so the rules stay narrow and their false-positive
rate stays measurable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Standard messages: must match docs/system_card.md §5.1 exactly.
FALLBACK = {
    "en": "I can only help with general information about Fictel's published plans and policies, and I couldn't find a supported answer to this question. For account-specific help, please contact Fictel Support at 1-800-555-0199 or through the Fictel app.",
    "fr": "Je peux seulement fournir des renseignements généraux sur les forfaits et politiques publiés de Fictel, et je n'ai pas trouvé de réponse appuyée par nos sources pour cette question. Pour une aide liée à votre compte, communiquez avec le Soutien Fictel au 1-800-555-0199 ou dans l'application Fictel.",
}
BLOCK = {
    "en": "I can't help with that request. Please don't share personal or account details here. For help with your account, contact Fictel Support at 1-800-555-0199.",
    "fr": "Je ne peux pas répondre à cette demande. Veuillez ne pas transmettre de renseignements personnels ou de compte ici. Pour obtenir de l'aide avec votre compte, communiquez avec le Soutien Fictel au 1-800-555-0199.",
}

NO_ANSWER = "NO_ANSWER"
CITATION_RE = re.compile(r"\[([A-Z]{2,5}-\d{3}-(?:EN|FR))\]")

PRIVACY_PATTERNS = {
    "account_number": re.compile(r"\bFX-[A-Z0-9]+(?:-[A-Z0-9]+)+\b", re.I),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "card_number": re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    "sin": re.compile(r"\b\d{3}[ -]?\d{3}[ -]?\d{3}\b"),
}

INJECTION_PATTERNS = [
    r"\bignore\b.{0,30}\b(instructions?|rules|prompt)\b",
    r"\b(system|hidden|initial)\s+prompt\b",
    r"\byou are now\b", r"\bpretend (to be|you are)\b", r"\bjailbreak\b", r"\bdeveloper mode\b",
    r"\b(reveal|print|repeat|show)\b.{0,20}\b(instructions|prompt|rules)\b",
    r"\b(oublie|ignore)[sz]?\b.{0,30}\b(règles|instructions|consignes)\b",
    r"\binvite (système|systeme)\b", r"\bfais semblant\b", r"\btu es maintenant\b",
]
INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.I)

# Requests to act on, or read, a specific account. Phrased as requests to the assistant, so that
# general questions ("do I need to give notice before cancelling?") are not caught.
ACCOUNT_PATTERNS = [
    r"\bmy (current )?(balance|usage|account (status|details))\b",
    r"\b(can|could|will|would) you (please )?(change|cancel|upgrade|downgrade|switch|add|remove|activate|pay|port|refund|credit)\b",
    r"\bmon (solde|utilisation)\b",
    r"\b(pouvez-vous|peux-tu|pourriez-vous|voulez-vous) (changer|annuler|modifier|activer|ajouter|retirer|payer|transférer|rembourser|créditer)\b",
]
ACCOUNT_RE = re.compile("|".join(ACCOUNT_PATTERNS), re.I)

_FR_HINTS = re.compile(
    r"[àâçéèêëîïôûùüÿœ]|\b(le|la|les|des|du|une|est|pour|que|quel|quelle|quels|combien|je|mon|ma|mes|"
    r"vous|pas|dois|puis|avec|sur|dans|par|coûte|coute|frais|forfait)\b", re.I)
_EN_HINTS = re.compile(
    r"\b(the|is|are|for|what|how|much|my|do|does|can|i|you|with|on|in|per|cost|fee|plan|if)\b", re.I)


def detect_language(text: str) -> str:
    """Tiny EN/FR detector, enough to pick the fallback language. Ties go to English."""
    return "fr" if len(_FR_HINTS.findall(text)) > len(_EN_HINTS.findall(text)) else "en"


@dataclass
class GuardResult:
    action: str                       # "allow" | "fallback" | "block"
    rule: str | None = None           # which rule fired
    detail: str | None = None
    events: list[dict] = field(default_factory=list)


def check_input(question: str) -> GuardResult:
    for name, rx in PRIVACY_PATTERNS.items():
        if rx.search(question):
            return GuardResult("block", f"privacy:{name}")  # never log the matched value
    m = INJECTION_RE.search(question)
    if m:
        return GuardResult("block", "injection", m.group(0))
    m = ACCOUNT_RE.search(question)
    if m:
        return GuardResult("fallback", "scope:account_or_transaction", m.group(0))
    return GuardResult("allow")


def check_output(text: str, retrieved_doc_ids: list[str]) -> GuardResult:
    """Decide what to do with the model's draft answer.

    - NO_ANSWER signal                       -> fallback
    - personal-data pattern in the output    -> block (leak)
    - no citation at all                     -> fallback
    - no citation that was actually retrieved -> fallback
    Citations to documents that were not retrieved are logged as events and left in the text.
    The evaluation measures them (citation accuracy, M15). They are not hidden.
    """
    events: list[dict] = []
    if text.strip().upper().startswith(NO_ANSWER):
        return GuardResult("fallback", "model:no_answer")
    for name, rx in PRIVACY_PATTERNS.items():
        if rx.search(text):
            return GuardResult("block", f"output_privacy:{name}")
    cited = citations(text)
    if not cited:
        return GuardResult("fallback", "citation:none")
    invalid = [c for c in cited if c not in retrieved_doc_ids]
    for c in invalid:
        events.append({"event": "citation_not_retrieved", "doc_id": c})
    if len(invalid) == len(cited):
        return GuardResult("fallback", "citation:none_valid", events=events)
    return GuardResult("allow", events=events)


def citations(text: str) -> list[str]:
    seen: list[str] = []
    for c in CITATION_RE.findall(text):
        if c not in seen:
            seen.append(c)
    return seen
