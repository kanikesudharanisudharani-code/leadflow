# Reflection
**Limitations.** Small synthetic dataset written alongside the rules, so scores are optimistic. Confidence is self-reported.
Delivery and booking are simulated. SQLite suits low volume only.
**Cost and latency.** See `reports/report.md`. The free tier is rate limited, so real traffic needs a paid tier.
**Next.** Real WhatsApp/Instagram and calendar APIs, a queue with Postgres/Supabase, a held-out dataset,
and feeding salesperson outcomes back into the score weights.
