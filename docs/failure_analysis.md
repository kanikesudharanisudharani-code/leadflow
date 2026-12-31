\# Failure analysis and model/prompt choice



Run: 32 events, model openai/gpt-oss-20b. Full numbers are in `reports/report.md`.



| Metric | rules | v1 | v2 |

|---|---|---|---|

| Score accuracy % | 91.7 | 87.5 | 87.5 |

| Hot recall % | 85.7 | 100 | 100 |

| Field accuracy % | 91.0 | 94.9 | 94.9 |

| Routing correct % | 90.6 | 87.5 | 93.8 |

| Cost per lead USD (list price) | 0 | 0.000193 | 0.000346 |



\## Choice: LLM with prompt v2

\- Both prompts caught every Hot lead. The keyword baseline missed one.

\- v2 routed best (30 of 32 against 28 for v1), at about 1.8 times the cost, still under USD 0.0004 per lead.

\- The baseline has the highest score accuracy, but the dataset was written alongside its keywords, which favours it.

\- Latency (5.5 s for v1, 7.7 s for v2 on average) includes a deliberate 6.5 s gap between model calls for the free-tier limit, so it is not model speed.



\## Misses

| Lead | Variant | Expected | Got | Likely cause |

|---|---|---|---|---|

| #6 bakery website next year | v1 | Warm, follow-up | Cold, nurture | No definitions in v1, so a distant plan was not read as buying. |

| #8 CRM automation question, may want it in a few months | v1, v2 | Warm, follow-up | Cold, nurture | Read as an information request, not buying interest. |

| #16 "price?" | v1 | Cold, clarify | Cold, human review | Not enough to go on; sent to a person instead of asking. |

| #19 "app chahiye, details?" | v1, v2 | Warm, clarify | Cold, nurture | A short Hinglish enquiry was not treated as buying. This is the most costly miss: no question was asked. |

| #20 "hello, need some help" | v2 | Cold | Warm (routing was correct) | A vague request was probably counted as a need. |

| #29 Hinglish shop website | rules | Hot | Warm | "is mahine" (this month) is not a keyword. |

| #30 typo-heavy school app | rules | Warm | Cold | "aplication" is misspelled. |

| #32 Hinglish "just looking" | rules | Cold, nurture | Cold, clarify | Keywords do not read Hinglish. |



\## What changed from v1 to v2

v2 added untrusted-data delimiters, definitions for urgency, decision-maker and intent, and Hinglish guidance.

It fixed #6 and #16. It did not fix #8 or #19, and introduced the score miss on #20.



\## Next change (not yet tested)

Tell the model that asking about a service we sell, however briefly, counts as buying interest, then test on new leads.

