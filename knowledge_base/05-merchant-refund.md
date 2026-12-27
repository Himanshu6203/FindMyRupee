---
id: KB05
title: "Refund on a successful purchase"
source_type: project_assumption
source_url: "https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11822"
effective_from: ""
effective_until: ""
last_checked: "2026-12-26"
---

# Refund on a successful purchase

Checked facts:
- No fixed number of days for these refunds was found in the RBI payment aggregator rules checked. The merchant's own refund policy sets the time.
- RBI's 2020 payment aggregator guidelines say a merchant's website should show its time-line for returns and refunds. They were followed by 2025 Directions, so confirm this point still applies before quoting it.
- Refunds go to the original payment method by default.

PROJECT ASSUMPTION (demo app rule, not an RBI or NPCI rule):
- Refund started 7 days ago or less: ask the customer to wait.
- Refund started more than 7 days ago and not received: raise a ticket.
- Merchant has not started the refund: raise a merchant dispute ticket.
- These waiting times are ours. Never tell a customer that an official time limit has passed.

Do not apply the ₹100 per day rule. It is for failed payments only.
