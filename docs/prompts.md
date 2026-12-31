# Prompt pack
- `prompts/extract_v1.txt`: minimal baseline.
- `prompts/extract_v2.txt`: adds untrusted-data delimiters, definitions for urgency, decision-maker and intent, Hinglish handling, confidence.
- `prompts/schema.json`: output contract, checked in `leadflow/llm.py`; invalid output is sent back for repair.
The version and model are stored with every audit row.
