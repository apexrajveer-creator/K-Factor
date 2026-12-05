"""What a move changes in the position profile, as plain facts."""

from __future__ import annotations

import chess

from .profile import profile_position

# Rows that change after almost every move and would only add noise.
SKIP_LABELS = {"Points (Q9 R5 B3 N3 P1)", "Squares next to king attacked by opponent", "Bishops"}


def profile_changes(board: chess.Board, move: chess.Move) -> list[str]:
    """List the profile rows and concepts that differ after ``move`` is played in ``board``.

    Example: "Pawns | Doubled: Black — → c6, c7".
    """
    after = board.copy(stack=False)
    after.push(move)
    before_profile, after_profile = profile_position(board), profile_position(after)
    changes: list[str] = []
    for old, new in zip(before_profile.rows(), after_profile.rows()):
        if old["label"] in SKIP_LABELS:
            continue
        for side in ("white", "black"):
            if old[side] != new[side]:
                changes.append(f"{old['group']} | {old['label']}: {side.capitalize()} {old[side]} → {new[side]}")
    old_concepts = {c.text for c in before_profile.concepts}
    new_concepts = {c.text for c in after_profile.concepts}
    changes += [f"New: {text}" for text in sorted(new_concepts - old_concepts)]
    changes += [f"No longer: {text}" for text in sorted(old_concepts - new_concepts)]
    return changes
