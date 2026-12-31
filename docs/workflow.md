# Workflow
```mermaid
flowchart TD
  IG[Instagram webhook] --> N[Normalise]
  WEB[Website webhook] --> N
  N --> I{Seen event?}
  I -- yes --> X[Ignore]
  I -- no --> D[De-duplicate and store in SQLite]
  D --> G{Opt-out or sensitive? code rules}
  G -- opt-out --> O[Opted-out]
  G -- sensitive --> H[Human review]
  G -- no --> L[LLM extraction + schema validation]
  L -- fails after retries --> E[Error queue] --> H
  L --> S[Code scoring]
  S --> F{Injection or LLM flags sensitive?}
  F -- yes --> H
  F -- no --> M{Details missing?}
  M -- yes --> C[Ask up to 2 questions]
  M -- no --> Q{Confidence >= 0.6?}
  Q -- no --> H
  Q -- Hot --> B[Offer slots] --> R[Reply 1 or 2] --> K[Meeting Booked]
  Q -- Warm --> W[Personalised follow-up]
  Q -- Cold --> P[Nurture / park]
```
