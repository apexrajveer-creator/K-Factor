"""The prompt must contain exactly the verified facts."""

from chess_engine import CandidateMove, PositionAnalysis, Score
from llm.prompts import build_position_prompt

FEN = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"


def _analysis() -> PositionAnalysis:
    best = CandidateMove(1, "a1a8", "Ra8#", Score(mate=1), ["a1a8"], ["Ra8#"], "1. Ra8#")
    other = CandidateMove(2, "g1f2", "Kf2", Score(cp=-20), ["g1f2"], ["Kf2"], "1. Kf2")
    return PositionAnalysis(FEN, "white", "ok", [best, other], 10, "Stockfish 19", 0.1)


def test_prompt_contains_pieces_material_and_lines() -> None:
    prompt = build_position_prompt(_analysis())
    assert "White pieces: Kg1, Ra1" in prompt
    assert "Black pieces: Kg8, pawns f7 g7 h7" in prompt
    assert "White 5, Black 3; White is ahead by 2 point(s)" in prompt
    assert "Verdict from the best move's evaluation: White has a forced mate in 1 (symbol +−)." in prompt
    assert "1. Ra8# !  eval #1" in prompt  # only move: the alternative throws the win away
    assert "Kf2 ??  eval -0.20" in prompt
    assert "line: 1. Kf2" in prompt
    assert "Side to move: White" in prompt
    assert "King | Castling rights: White none; Black none" in prompt
    assert "Pawns | Passed:" in prompt


def test_verdict_wording() -> None:
    from llm.prompts import verdict
    assert verdict(Score(cp=10)) == "the position is roughly equal"
    assert verdict(Score(cp=-50)) == "Black is slightly better"
    assert verdict(Score(cp=104 * -1)) == "Black is clearly better"
    assert verdict(Score(cp=300)) == "White is winning"
    assert verdict(Score(mate=-3)) == "Black has a forced mate in 3"


def test_levels_change_style_not_rules() -> None:
    from llm.prompts import question_system_prompt, system_prompt
    club, expert = system_prompt("club"), system_prompt("expert")
    assert "Define each technical term" in club and "without defining it" in expert
    for prompt in (club, expert, question_system_prompt("advanced")):
        assert "Never invent moves" in prompt
        assert "minority attack" in prompt  # structural terms listed as allowed only when detected
    assert "## Short answer" in question_system_prompt("expert")
    assert system_prompt("nonsense") == system_prompt("expert")  # unknown level falls back to the default


def test_move_question_prompt_has_comparison_facts() -> None:
    from chess_engine.compare import compare_move
    from llm.prompts import build_move_question_prompt
    analysis = _analysis()
    comparison = compare_move(analysis, "g1f2")  # Kf2 is one of the analysed candidates: no engine needed
    prompt = build_move_question_prompt(analysis, comparison, "why_not", question="isn't the king safer?")
    assert "QUESTION: Why not Kf2?" in prompt
    assert "Asked move: Kf2 ??" in prompt
    assert "worse for White than the best move Ra8#" in prompt or "n/a (mate scores)" in prompt
    assert "Best move Ra8#" in prompt
    assert "isn't the king safer?" in prompt
