# Which parts of the AI stack this project uses

A term is here only if the project needs it. "Week" refers to [PLAN.md](PLAN.md). Nothing marked with a week exists yet.

| Layer | Built | Planned, and why | Left out |
|---|---|---|---|
| 1. Model fundamentals | | Context length and KV cache against injection position (8) | Mamba, MoE, JEPA, scaling laws: no question here needs them |
| 2. Training and alignment | | SFT, QLoRA, DPO for the scorer (7); synthetic data, deduplication (7); GRPO with a verifiable reward (loss inside budget and task done), only if SFT helps first | KTO, model merging, continued pretraining |
| 3. Inference and serving | | GGUF against AWQ, vLLM, prefix cache, time to first token, cost (8); cascade: rules first, model only when unsure (8) | TensorRT-LLM, multi-GPU parallelism: one 8 GB card |
| 4. Retrieval | | BM25 with dense search and reranking to find the policy clause behind a price (6); metadata filters as access control (6); graph of shared causes (6) | ColBERT, HyDE unless plain search fails |
| 5. Agents and tools | Tool calling, least privilege, approval by a person, delegation between agents | MCP gateway, checkpoints (4) | Tree of Thought |
| 6. Evaluation | Regression tests on published tables, offline evaluation, confidence intervals | Tracing with OpenTelemetry (8); judge calibration only where no exact check exists (9); contamination check (11) | A/B tests: no users yet |
| 7. Safety and security | Injection containment, least privilege, provenance, log | Data poisoning of the price model (10); adaptive red team (10); PII redaction in logs (4); probing the scorer (11) | Model extraction |
| 8. Multimodal | | OCR and a vision model for injections in scans (9) | Diffusion, NeRF, speech, depth |
| 9. Platform | CI | Docker (4), MLflow, DVC (5), GPU profiling (8), Kubernetes only for the load test (11) | Airflow, feature store, Ray |
| 10. Classical ML | | Gradient boosting, calibration (5); GNN against clustering (6); causal check of what raises loss (11) | Time series |

The right-hand column is deliberate. A reviewer trusts a project that uses fifteen tools for clear reasons more than one that
lists a hundred.
