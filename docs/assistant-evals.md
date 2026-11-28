# AI Assistant Evaluation Harness (`docs/assistant-evals.md`)

The evaluation suite in `backend/evals/assistant_cases.json` contains **25 cases** covering:
- `explain_flag`
- `approval_eligibility`
- `duplicates`
- `vendor_history`
- `summary`
- `missing_record`
- `prompt_injection` (`INV-NOV-0999`)
- `write_request_refusal`
- `out_of_scope`

## Running Offline (CI / FakeLLMProvider)

```bash
cd backend
pytest tests/llm/test_llm_orchestrator.py
```

## Running Live Against OpenAI

1. Seed the database: `python -m app.seed --reset`
2. Set `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env`.
3. Run:
```bash
cd backend
python evals/run_evals.py
```
Results are written to `backend/evals/results/<timestamp>.json` with `tool_accuracy`, `fact_accuracy`, `grounding_pass_rate`, `avg_tool_calls`, `p50_latency_ms`, and `p95_latency_ms`.

*(Live OpenAI evals were not executed in this sandbox because no API key or PostgreSQL instance was present.)*
