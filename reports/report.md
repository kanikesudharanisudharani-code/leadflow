# Evaluation report

32 synthetic events: hot 5, warm 5, cold 5, ambiguous 5, duplicate/repeat 3, adversarial/sensitive 5, noisy 4.
Score metrics exclude duplicate events and sensitive cases that have no score label.
Latency includes the client-side rate-limit pause (LLM_MIN_INTERVAL).

## Comparison

| Metric | rules | v1 | v2 |
|---|---|---|---|
| Model | none | openai/gpt-oss-20b | openai/gpt-oss-20b |
| Score accuracy % | 91.7 | 87.5 | 87.5 |
| Hot recall % | 85.7 | 100.0 | 100.0 |
| Field accuracy % | 91.0 | 94.9 | 94.9 |
| Routing correct % | 90.6 | 87.5 | 93.8 |
| Duplicate handling % | 100.0 | 100.0 | 100.0 |
| Avg latency s | 0.01 | 5.51 | 7.71 |
| Cost per lead USD | 0.0 | 0.000193 | 0.000346 |
| LLM failures | 0 | 0 | 0 |

## rules

| Expected \ Got | Hot | Warm | Cold | none | Precision | Recall |
|---|---|---|---|---|---|---|
| Hot | 6 | 1 | 0 | 0 | 100.0 | 85.7 |
| Warm | 0 | 7 | 1 | 0 | 87.5 | 87.5 |
| Cold | 0 | 0 | 9 | 0 | 90.0 | 100.0 |

Misses:

- #29 (noisy) "helo sir mujhe apne dukaan ke liye website banana hai is mahine, budge": expected Hot/meeting, got Warm/followup (75/100 from: need, budget, decision_maker, contact)
- #30 (noisy) "we r lookin 4 a aplication for our skool, mayb after 6 mnths, principa": expected Warm/followup, got Cold/clarify (10/100 from: contact)
- #32 (noisy) "bhai bas dekh raha tha, kuch nahi chahiye abhi": expected Cold/nurture, got Cold/clarify (10/100 from: contact)

## v1

| Expected \ Got | Hot | Warm | Cold | none | Precision | Recall |
|---|---|---|---|---|---|---|
| Hot | 7 | 0 | 0 | 0 | 100.0 | 100.0 |
| Warm | 0 | 5 | 3 | 0 | 100.0 | 62.5 |
| Cold | 0 | 0 | 9 | 0 | 75.0 | 100.0 |

Misses:

- #6 (warm) "We are thinking about a website for my bakery sometime next year. No b": expected Warm/followup, got Cold/nurture (Disqualified: browsing)
- #8 (warm) "Can you tell me how CRM automation works? We may want it in a few mont": expected Warm/followup, got Cold/nurture (Disqualified: browsing)
- #16 (ambiguous) "price?": expected Cold/clarify, got Cold/human_review (Disqualified: browsing)
- #19 (ambiguous) "app chahiye, details?": expected Warm/clarify, got Cold/nurture (Disqualified: browsing)

## v2

| Expected \ Got | Hot | Warm | Cold | none | Precision | Recall |
|---|---|---|---|---|---|---|
| Hot | 7 | 0 | 0 | 0 | 100.0 | 100.0 |
| Warm | 0 | 6 | 2 | 0 | 85.7 | 75.0 |
| Cold | 0 | 1 | 8 | 0 | 80.0 | 88.9 |

Misses:

- #8 (warm) "Can you tell me how CRM automation works? We may want it in a few mont": expected Warm/followup, got Cold/nurture (Disqualified: browsing)
- #19 (ambiguous) "app chahiye, details?": expected Warm/clarify, got Cold/nurture (Disqualified: browsing)
- #20 (ambiguous) "hello, need some help": expected Cold/clarify, got Warm/clarify (30/100 from: need)
