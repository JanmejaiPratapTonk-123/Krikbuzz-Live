import html
import logging
import re
from typing import Optional

from pydantic import BaseModel, Field

from app.ai.client import gemini_client

logger = logging.getLogger(__name__)


class ModerationDecision(BaseModel):
    allowed: bool
    category: str = Field(
        default="clean",
        description="One of: clean, profanity, hate_speech, harassment, threat, spam",
    )
    reason: str = Field(default="")


# Deterministic multilingual abuse/threat/XSS patterns (English, Hindi, Hinglish)
_XSS_PATTERNS = [
    re.compile(r"<\s*script", re.IGNORECASE),
    re.compile(r"<\s*/\s*script", re.IGNORECASE),
    re.compile(r"<\s*iframe", re.IGNORECASE),
    re.compile(r"<\s*svg", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"\bon(?:error|load|click|mouseover|focus)\s*=", re.IGNORECASE),
]

_ENGLISH_ABUSE_TERMS = {
    "fuck",
    "fucker",
    "fucking",
    "shit",
    "bullshit",
    "bitch",
    "bitches",
    "asshole",
    "bastard",
    "cunt",
    "dick",
    "slut",
    "whore",
    "retard",
    "retarded",
    "nigger",
    "nigga",
    "faggot",
    "motherfucker",
    "cocksucker",
    "rape",
    "terrorist",
}

_HINDI_HINGLISH_ABUSE_TERMS = {
    "chutiya",
    "chutiye",
    "chutya",
    "chootiya",
    "madarchod",
    "maderchod",
    "maadarchod",
    "behenchod",
    "bhenchod",
    "behanchod",
    "bhosdike",
    "bhosdi",
    "bhosda",
    "gaandu",
    "gandu",
    "gaand",
    "randi",
    "harami",
    "haramzada",
    "kamina",
    "kameena",
    "lauda",
    "loda",
    "lund",
    "chut",
    "choot",
    "suar",
    "kutta",
    "kutte",
    "ullu ka pattha",
    "tatti",
    "chinal",
    "bhadwa",
    "bhadwe",
    "dalal",
    "mc",
    "bc",
    "mkc",
    "bkl",
    "bsdk",
}

_THREAT_PATTERNS = [
    re.compile(r"\b(i\s+will|gonna|going\s+to)\s+(kill|murder|shoot|stab|bomb|beat)\b", re.IGNORECASE),
    re.compile(r"\b(kill\s+yourself|kys|go\s+die|mar\s+ja|jaan\s+se\s+maar)\b", re.IGNORECASE),
    re.compile(r"\b(teri\s+maa|teri\s+behen|maa\s+ki\s+chut|behen\s+ki)\b", re.IGNORECASE),
]

_LEET_MAP = str.maketrans(
    {
        "@": "a",
        "4": "a",
        "0": "o",
        "1": "i",
        "!": "i",
        "3": "e",
        "$": "s",
        "5": "s",
        "7": "t",
    }
)


def _normalize_for_match(text: str) -> str:
    lowered = text.lower().translate(_LEET_MAP)
    # Collapse separators inside obfuscated words like f.u.c.k or b_c
    collapsed = re.sub(r"(?<=\w)[._\-*]+(?=\w)", "", lowered)
    return collapsed


def check_xss(text: str) -> bool:
    return any(p.search(text) for p in _XSS_PATTERNS)


def sanitize_chat_text(text: str) -> str:
    """Escape HTML special characters to neutralize any residual markup."""
    return html.escape(text.strip(), quote=True)


def deterministic_moderation(text: str, strict: bool = False) -> ModerationDecision:
    if check_xss(text):
        return ModerationDecision(
            allowed=False,
            category="xss_injection",
            reason="HTML or script injection is not permitted in chat.",
        )

    normalized = _normalize_for_match(text)
    for pattern in _THREAT_PATTERNS:
        if pattern.search(normalized):
            return ModerationDecision(
                allowed=False,
                category="threat",
                reason="Threatening or violent language is not allowed.",
            )

    tokens = set(re.findall(r"[a-z0-9]+", normalized))
    # Also check collapsed alphanumeric string without spaces for obfuscated phrases
    spaceless = re.sub(r"[^a-z0-9]", "", normalized)

    all_terms = _ENGLISH_ABUSE_TERMS | _HINDI_HINGLISH_ABUSE_TERMS
    for term in all_terms:
        if " " in term:
            if term in normalized:
                return ModerationDecision(
                    allowed=False,
                    category="profanity",
                    reason="Abusive or offensive language is not allowed.",
                )
        elif term in tokens:
            return ModerationDecision(
                allowed=False,
                category="profanity",
                reason="Abusive or offensive language is not allowed.",
            )
        elif len(term) >= 5 and term in spaceless:
            return ModerationDecision(
                allowed=False,
                category="profanity",
                reason="Abusive or offensive language is not allowed.",
            )

    if strict:
        # Elevated fallback checks during AI outage (spam/repetition/suspicious harassment)
        if len(text) > 12 and sum(1 for c in text if c.isupper()) / len(text) > 0.85 and len(tokens) > 2:
            # Allow short cheers like "INDIA!" or "SIX!", only reject long screaming spam
            if len(text) > 40:
                return ModerationDecision(
                    allowed=False,
                    category="spam",
                    reason="Excessive uppercase spam is blocked while AI moderation is degraded.",
                )
        if re.search(r"(.)\1{9,}", text):
            return ModerationDecision(
                allowed=False,
                category="spam",
                reason="Repeated character spam is not allowed.",
            )

    return ModerationDecision(allowed=True, category="clean", reason="")


async def moderate_chat_message(text: str) -> ModerationDecision:
    """
    Two-stage moderation:
    1. Deterministic English/Hindi/Hinglish & XSS filter.
    2. Google Gemini structured moderation (with safe strict fallback on AI outage).
    """
    det = deterministic_moderation(text, strict=False)
    if not det.allowed:
        return det

    if gemini_client.is_available():
        system_prompt = (
            "You are a strict live sports chat moderator for an Indian & international cricket audience. "
            "Detect abusive, hateful, threatening, sexually explicit, harassing, or toxic content in "
            "English, Hindi, and Hinglish (Romanized Hindi). "
            "Allow normal passionate cricket banter like 'Kohli is the goat!', 'What a yorker!', 'Come on India!'. "
            "Reject personal attacks, slurs, profanity, threats, and Hindi/Hinglish abuses. "
            "Return JSON matching the schema."
        )
        ai_decision: Optional[ModerationDecision] = await gemini_client.generate_structured(
            prompt=f"Moderate this fan chat message:\n{text}",
            system_instruction=system_prompt,
            response_schema=ModerationDecision,
            temperature=0.0,
        )
        if ai_decision is not None:
            return ai_decision

        # AI was configured/expected but failed/timed out -> apply elevated strict fallback
        logger.warning("AI moderation unavailable; enforcing elevated deterministic fallback")
        return deterministic_moderation(text, strict=True)

    return deterministic_moderation(text, strict=True)
