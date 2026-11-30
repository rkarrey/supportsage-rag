# Evidence: Nebius model tests (stage 0)

Raw results behind decisions D-006, D-007 and D-008 in [decision-log.md](decision-log.md). Run on 2026-11-11 against the Nebius Token Factory OpenAI-compatible endpoint (`https://api.tokenfactory.nebius.com/v1/`). The API key is never recorded here.

## 1. Model listing
The key authenticated and `models.list()` returned **23 models**, of which one is an embedding model:

- Chat / general: MiniMaxAI/MiniMax-M3, MiniMaxAI/MiniMax-M3.1-Flash, NousResearch/Hermes-4-405B, Qwen/Qwen3-235B-A22B-Instruct-2507, Qwen/Qwen3-30B-A3B-Instruct-2507, Qwen/Qwen3.8-27B, deepseek-ai/DeepSeek-V4-Pro-0813, deepseek-ai/DeepSeek-V4.1-Flash-1017, google/gemma-3-27b-it, meta-models/muse-spark-open, moonshotai/Kimi-K3, moonshotai/Kimi-K3.1-Pro, nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B, nvidia/Nemotron-3-Ultra-550b-a55b, nvidia/Nemotron-3.5-Super-VL, nvidia/Nemotron-3_5-Lightning, nvidia/nemotron-3-super-120b-a12b, openai/gpt-oss-120b, reflection/beam, zai-org/GLM-5.2, zai-org/GLM-5.3, zai-org/GLM-5.3-Flash
- Embedding: **Qwen/Qwen3-Embedding-8B** (the only one)

## 2. First test run: all calls failed
Every embedding and chat call returned `402 Payment Required: You have exhausted your budget`. The key was valid (model listing worked), but the Token Factory account had no balance. The console at console.nebius.com showed a $25 balance, but that is the Nebius AI Cloud product; tokenfactory.nebius.com showed $0. Per Nebius's docs, Token Factory has its own billing account.

## 3. Second test run (after the Token Factory balance was available)

Same prompt for chat: "In one sentence, what is hybrid search in RAG?", `max_tokens=200`, `temperature=0`, one call per model.

| Model | Type | Result | Latency | Tokens in/out | Notes |
|---|---|---|---|---|---|
| Qwen/Qwen3-Embedding-8B | embedding | OK | 2.23 s (2 inputs) | n/a | 4096 dimensions |
| Qwen/Qwen3-30B-A3B-Instruct-2507 | chat | OK | **0.88 s** | 20 / 36 | Sensible one-sentence answer |
| deepseek-ai/DeepSeek-V4.1-Flash-1017 | chat | OK | 3.82 s | 42 / 106 | Sensible answer, longer |
| openai/gpt-oss-120b | chat | **Not tested** | n/a | n/a | My test script crashed printing a non-ASCII hyphen on the Windows console (`UnicodeEncodeError`). Not an API failure. |

## 4. Limitations of this evidence
- One call per model, so latency is a rough single sample, not a benchmark.
- The prompt is trivial and does not test grounding, citation, instruction-following over long context, or faithfulness.
- The first embedding call includes connection setup, so 2.23 s is probably inflated.
- Only three of the 22 chat models were tried; gpt-oss-120b's untested result is a scripting problem, not a verdict on the model.
