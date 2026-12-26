---
id: KB13
title: "Duplicate payments, undelivered orders and money received by mistake"
source_type: project_assumption
source_url: "https://bfsi.eletsonline.com/upi-dispute-rules-npci/"
effective_from: ""
effective_until: ""
last_checked: "2026-12-26"
---

# Duplicate payments, undelivered orders and money received by mistake

- Reported background: NPCI circular OC 240/2026-27 added dispute reason codes for duplicate payments and for goods never delivered, live since 25 November 2026. This comes from industry reports, not the circular itself.

PROJECT ASSUMPTION (demo app rules):
- Same merchant and amount paid twice, both successful: raise a duplicate payment ticket.
- Paid but nothing delivered, and the merchant is not replying: raise a merchant dispute ticket. If the customer describes deception, treat it as fraud.
- Several failed attempts that were all debited: treat each one as a separate failed payment.
- Money received from a stranger: do not spend it, and do not send it back privately because a caller asks. Tell the bank and let it handle the return. Never share a PIN or OTP or approve a request.
- Never promise a refund in any of these cases.
