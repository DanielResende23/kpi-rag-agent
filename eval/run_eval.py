"""Evaluate the agent on the golden set: retrieval hit rate, fact accuracy and tool use.

Usage:
    uv run python eval/run_eval.py            # ask every question and score
    uv run python eval/run_eval.py --rescore  # score the saved answers again (no API calls)

Writes eval/results.md and eval/results.csv.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import yaml

from agent.scoring import score_answer

HERE = Path(__file__).resolve().parent


def ask_all(questions: list[dict]) -> list[dict]:
    from agent.agent import KpiAgent

    agent = KpiAgent()
    rows = []
    for q in questions:
        started = time.perf_counter()
        answer = agent.ask(q["question"])
        elapsed = time.perf_counter() - started
        retrieved_docs = [h["doc"] for h in answer.retrieved]
        rows.append({
            "id": q["id"],
            "question": q["question"],
            "retrieval_hit": (q["expected_doc"] in retrieved_docs) if q.get("expected_doc") else None,
            "used_sql": bool(answer.sql),
            "sql_expected": bool(q.get("needs_sql")),
            "seconds": round(elapsed, 1),
            "answer": answer.text.replace("\n", " "),
            "sql": " ;; ".join(s.replace("\n", " ") for s in answer.sql),
        })
        print(f"{q['id']} retrieval={rows[-1]['retrieval_hit']} sql={rows[-1]['used_sql']} ({elapsed:.1f}s)")
        time.sleep(1)  # stay inside free-tier rate limits
    return rows


def report(df: pd.DataFrame) -> None:
    retrieval = df["retrieval_hit"].dropna().astype(bool)
    sql_rows = df[df["sql_expected"]]
    summary = {
        "Perguntas": len(df),
        "Respostas com todos os fatos e números esperados": f"{df['facts_ok'].sum()} de {len(df)} ({df['facts_ok'].mean():.0%})",
        "Documento certo recuperado (top 4)": f"{retrieval.mean():.0%} de {len(retrieval)}",
        "Usou SQL quando precisava de número": f"{sql_rows['used_sql'].mean():.0%} de {len(sql_rows)}",
        "Tempo médio por resposta": f"{df['seconds'].mean():.1f} s",
    }
    df.to_csv(HERE / "results.csv", index=False)
    lines = ["# Resultado da avaliação", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in summary.items()]
    lines += ["", "| ID | Pergunta | Fatos ok | Doc certo | SQL | O que faltou |", "|---|---|---|---|---|---|"]
    for r in df.itertuples():
        hit = "" if pd.isna(r.retrieval_hit) else ("sim" if r.retrieval_hit else "não")
        lines.append(
            f"| {r.id} | {r.question} | {'sim' if r.facts_ok else 'não'} | {hit} | {'sim' if r.used_sql else ''} | {r.failures} |"
        )
    (HERE / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(*[f"{k}: {v}" for k, v in summary.items()], sep="\n")


def main() -> None:
    questions = yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8"))
    if "--rescore" in sys.argv:
        df = pd.read_csv(HERE / "results.csv")
        df["retrieval_hit"] = df["retrieval_hit"].map({True: True, False: False, "True": True, "False": False})
        if "sql" not in df:  # answers saved before the runner kept the generated SQL
            df["sql"] = ""
        df["sql"] = df["sql"].fillna("")
    else:
        df = pd.DataFrame(ask_all(questions))
    by_id = {q["id"]: q for q in questions}
    scores = [score_answer(a, by_id[i]) for i, a in zip(df["id"], df["answer"], strict=True)]
    df["facts_ok"] = [s.ok for s in scores]
    df["failures"] = ["; ".join(s.failures) for s in scores]
    report(df)


if __name__ == "__main__":
    main()
