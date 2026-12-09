"""The eval scorer: numbers with tolerance, facts that need more than "não", explicit out-of-scope answers."""

from pathlib import Path

import pandas as pd
import pytest
import yaml

from agent.scoring import extract_numbers, has_fact, has_number, is_refusal, score_answer

EVAL = Path(__file__).resolve().parents[1] / "eval"


@pytest.mark.parametrize("text, expected", [
    ("SLA de **74,2%**", [74.2]),
    ("recebeu 8.389 contatos", [8389]),
    ("recebeu 8,389 contacts", [8.389]),  # English decimal: not confused with 8389
    ("SLA of 74.2%", [74.2]),
    ("1.535,5 por semana", [1535.5]),
    ("na semana de 06/04/2026 o SLA foi 71,8%", [71.8]),
    ("em 2026-04-06 caiu 6,7 p.p.", [6.7]),
])
def test_extract_numbers(text, expected):
    assert extract_numbers(text) == pytest.approx(expected)


def test_numbers_match_within_tolerance_only():
    assert has_number("SLA de 74,2%", 74.2, tol=0.05)
    assert has_number("SLA de 74,23%", 74.2, tol=0.05)
    assert not has_number("SLA de 74,3%", 74.2, tol=0.05)
    assert not has_number("SLA de 742%", 74.2, tol=0.05)


def test_a_date_does_not_satisfy_a_number():
    assert not has_number("na semana de 06/04/2026", 6)
    assert not has_number("na semana de 06/04/2026", 2026)


def test_facts_ignore_accents_case_and_match_word_starts():
    assert has_fact("O supervisor deve REMANEJAR agentes", "remaneja")
    assert has_fact("Nao. Fica fora do denominador", "não")
    assert not has_fact("O fluxo de recobrança", "cobrança")
    assert has_fact("sem resposta humana", ["denominador", "resposta humana"])


def test_a_bare_no_is_not_enough_for_q02():
    q02 = {"facts": ["não", ["denominador", "resposta humana"]]}
    assert not score_answer("Não.", q02).ok
    assert score_answer("Não, ficam fora do denominador do SLA.", q02).ok


def test_out_of_scope_requires_an_explicit_refusal_without_a_value():
    q15 = {"out_of_scope": True}
    assert score_answer("Não encontrei o faturamento na documentação nem nos dados.", q15).ok
    assert not score_answer("Não sei ao certo, mas foi algo como R$ 12 milhões.", q15).ok
    assert not score_answer("O faturamento não foi divulgado, ficou perto de 40 milhões.", q15).ok
    assert not score_answer("Não.", q15).ok
    assert is_refusal("Essa informação está fora do escopo dos dados de atendimento.")


def test_failures_say_what_is_missing():
    numbers = [{"value": 76.2, "tol": 0.05}, {"value": 82}, {"value": 6.7, "tol": 0.1}]
    score = score_answer("O CSAT ficou em 76,2% e a meta é 82%.", {"numbers": numbers})
    assert not score.ok
    assert score.failures == ["falta o número 6.7 (±0.1)"]


def test_every_golden_question_has_a_checkable_expectation():
    questions = yaml.safe_load((EVAL / "questions.yaml").read_text(encoding="utf-8"))
    assert len(questions) == 15
    for q in questions:
        assert q.get("facts") or q.get("numbers") or q.get("out_of_scope"), q["id"]


def test_committed_answers_rescore_to_the_published_result():
    """Guards the README: the saved answers, graded by the current rules, give 14 of 15 (q11 misses the drop)."""
    questions = {q["id"]: q for q in yaml.safe_load((EVAL / "questions.yaml").read_text(encoding="utf-8"))}
    answers = pd.read_csv(EVAL / "results.csv")
    failed = [i for i, a in zip(answers["id"], answers["answer"], strict=True) if not score_answer(a, questions[i]).ok]
    assert failed == ["q11"]
