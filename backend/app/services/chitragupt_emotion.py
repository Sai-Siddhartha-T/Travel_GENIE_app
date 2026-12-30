"""Emotion, urgency, and conversational tone cue analyzer for Chitragupt.

NOTE: Detected emotional cues are strictly conversational adaptation hints.
They must NEVER be treated as clinical assessments or used as booking/payment
authorization.
"""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class EmotionSignal:
    label: str  # frustrated | hurried | uncertain | excited | calm | neutral
    urgency: str  # high | normal | low
    signals: list[str]
    style_directive: str

    def to_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "urgency": self.urgency,
            "signals": self.signals,
            "style_directive": self.style_directive,
        }


_FRUSTRATED_PATTERNS = (
    "ugh", "annoyed", "frustrated", "not working", "taking forever", "why isn't",
    "broken", "failed again", "stuck", "irritated", "fed up", "useless", "wrong",
    "pareshan", "gussa", "bakwas", "nahi chal raha", "stop repeating", "already told",
)
_HURRIED_PATTERNS = (
    "asap", "quickly", "hurry", "fast", "urgent", "right now", "immediately",
    "in a rush", "no time", "jaldi", "turant", "abhi", "fatafat",
)
_UNCERTAIN_PATTERNS = (
    "not sure", "maybe", "confused", "unsure", "don't know", "confused",
    "which one", "help me decide", "suggest", "samajh nahi", "pata nahi", "doubt",
)
_EXCITED_PATTERNS = (
    "excited", "awesome", "amazing", "can't wait", "yay", "woohoo", "love it",
    "perfect", "super", "great trip", "maza", "fantastic", "thrilled",
)
_CALM_PATTERNS = (
    "please", "thank you", "thanks", "no rush", "whenever", "relaxed", "peaceful",
    "shukriya", "dhanyavad",
)


def analyze_emotion(text: str) -> EmotionSignal:
    lower = (text or "").strip().lower()
    matched: list[str] = []

    frust_hits = [p for p in _FRUSTRATED_PATTERNS if p in lower]
    hurry_hits = [p for p in _HURRIED_PATTERNS if p in lower]
    uncert_hits = [p for p in _UNCERTAIN_PATTERNS if p in lower]
    excite_hits = [p for p in _EXCITED_PATTERNS if p in lower]
    calm_hits = [p for p in _CALM_PATTERNS if p in lower]

    exclam_burst = bool(re.search(r"!{2,}", text or ""))
    urgency = "high" if (hurry_hits or (frust_hits and exclam_burst)) else "normal"

    if frust_hits:
        matched.extend(frust_hits[:4])
        if exclam_burst:
            matched.append("multiple_exclamations")
        return EmotionSignal(
            label="frustrated",
            urgency="high" if hurry_hits or exclam_burst else urgency,
            signals=matched,
            style_directive=(
                "The user may feel frustrated. Respond calmly and empathetically in one short sentence, "
                "do NOT repeat previously known questions, and prioritize executing their exact fix immediately."
            ),
        )

    if hurry_hits:
        matched.extend(hurry_hits[:4])
        return EmotionSignal(
            label="hurried",
            urgency="high",
            signals=matched,
            style_directive=(
                "The user appears hurried. Keep your response crisp, concise, and action-first. "
                "Lead immediately with results or numbers."
            ),
        )

    if uncert_hits:
        matched.extend(uncert_hits[:4])
        return EmotionSignal(
            label="uncertain",
            urgency="low",
            signals=matched,
            style_directive=(
                "The user may feel uncertain. Offer 2 clear, concise options with one practical recommendation "
                "and ask a single focused clarifying question if needed."
            ),
        )

    if excite_hits or exclam_burst:
        matched.extend(excite_hits[:4])
        if exclam_burst:
            matched.append("exclamation_energy")
        return EmotionSignal(
            label="excited",
            urgency="normal",
            signals=matched,
            style_directive=(
                "Match the user's positive energy warmly and naturally while staying crisp and helpful. "
                "Never skip confirmation gates because of enthusiasm."
            ),
        )

    if calm_hits:
        matched.extend(calm_hits[:3])
        return EmotionSignal(
            label="calm",
            urgency="low",
            signals=matched,
            style_directive="Maintain a calm, composed, polite JARVIS-like executive tone.",
        )

    return EmotionSignal(
        label="neutral",
        urgency="normal",
        signals=[],
        style_directive="Maintain a calm, intelligent, concise JARVIS-like operating tone.",
    )
