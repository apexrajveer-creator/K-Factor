"""Mechanical positional features (Phase 3). Facts about the board, not verdicts."""

from .concepts import GENERAL_TERMS, VOCABULARY, Concept, Term, detect_concepts, term_kind
from .diff import profile_changes
from .profile import PositionProfile, profile_position
from .assessment import PRINCIPLES, Assessment, PositionType, assess_position, game_phase  # noqa: E402  (needs profile)

__all__ = ["GENERAL_TERMS", "VOCABULARY", "Concept", "Term", "detect_concepts", "term_kind", "profile_changes",
           "PositionProfile", "profile_position", "PRINCIPLES", "Assessment", "PositionType", "assess_position",
           "game_phase"]
