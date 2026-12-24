---
type: Attested Computation
title: Business rates from past jobs
description: Works out what a business usually charges and pays, item by item, and what past jobs left after bills, from its own old quotes, invoices and supplier bills.
tags: [pricing, estimating, rates, archive, margin]
status: draft
runtime: python
computation: /references/computations/business_rates.py
entry_point: business_rates
computation_sha256: cac80366c81f2f65b89adb930a579d2e40d4fc03a2504ccee8a99fa3a0074cae
parameters:
  - { name: records, type: json, required: true }
  - { name: on_date, type: date, required: true }
  - { name: old_after_days, type: decimal, required: false, default: 365 }
executor:
  resource: /references/run_computation.md
  receipt: [computation, computation_sha256, parameters, result, fields]
attester:
  resource: /references/attesters/check_receipt.py
generated: { by: claude/opus-5.6, at: 2026-12-25T00:00:00Z }
---

# Definition

Every figure is ex GST.

- **Selling rates** come from quotes and invoices, **buying rates** from supplier and subbie bills. For each item and unit: the latest rate and its date, the typical rate (the median), the lowest, the highest and how many times it was seen. The same rate on a quote and its invoice for one job counts once.
- A rate whose latest date is more than `old_after_days` ago is marked **old**. It is not adjusted for price rises: check it before using it.
- **What a job left** is its invoices less the bills found for it. It isn't the job's profit: the owner's own labour, overheads and any bill that wasn't in the archive are missing.
- **Labour rate** is the latest hourly labour rate charged.

# Computation

Runs `business_rates()` in [business_rates.py](/references/computations/business_rates.py).
`tools/archive.py rates` passes it the records read from the user's archive.
