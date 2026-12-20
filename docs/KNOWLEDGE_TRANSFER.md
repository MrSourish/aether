# AETHER — Knowledge Transfer & Future AI Compatibility

AETHER exports personal intelligence as a **provider-independent, versioned ZIP bundle** (`schema_version: 1.0`).

## Bundle Contents

- `manifest.json`: Dataset ID, version, timestamp, statistics, and quality-control validation report.
- `identity.json`, `personality.json`, `behaviour.json`, `interests.json`, `preferences.json`, `values.json`, `relationships.json`, `goals.json`, `experiences.json`: Confirmed intelligence records per category.
- `memories.json`: Active long-term memories with confidence and importance scores.
- `training_examples.jsonl`: Instruction-response pairs for LoRA/SFT fine-tuning of a base model.
- `evaluation_examples.jsonl`: Evaluation prompts and reference answers to test recall accuracy.
- `sources.json`: Source provenance metadata.

## Consuming the Bundle in Future AI Systems

1. **Runtime Context / RAG**: Load `memories.json` and category JSONs into any vector store or context builder.
2. **Fine-Tuning**: Feed `training_examples.jsonl` into standard SFT pipelines (e.g. Unsloth, Axolotl, HuggingFace TRL).
3. **Evaluation**: Run `evaluation_examples.jsonl` against the target model to measure preference, goal, and knowledge recall.
