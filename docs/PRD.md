# FindMyRupee: product requirements

**Status:** version 1.1. The AI agent has been tried once on the tuning queries and improved, but not yet measured on the test queries. **Last updated:** 26 December 2026

## Problem
When a UPI payment gets stuck, people don't know where the money is, who has to act, or how long to wait. The app sends them to the bank and the bank sends them back to the app.

- In a small 2022 survey, about 3 in 4 people with a failed payment said the refund took more than 7 days. ([Dvara Research](https://dvararesearch.com/wp-content/uploads/2023/12/Dvara-Research-Centre-for-Social-and-Behavioural-Change-UPI-Quantitative-Report.pdf))
- In a 2025 survey of 3,283 UPI users, 40% had no clear guidance when a payment went wrong, and only 8% of personal users had complained in the app. (Artha Global, via [NetMission.Asia](https://netmission.asia/2026/12/10/closing-the-accountability-gap-in-indias-upi-grievance-redress-system-community-contribution/))
- In interviews, users could not find the complaint option, and the issue categories did not fit their problem. ([Dvara Research](https://dvararesearch.com/centre-for-customer-protection/field-notes-how-constrained-users-engage-with-the-grms-of-upi-apps/))

## Users
- **The customer** whose payment failed, went to the wrong person or was taken by fraud. Often worried, often writing short or messy English, sometimes Hinglish.
- **The support person** who gets the hard cases and should not have to ask everything again.

## Goals and targets
Measured on 171 test queries that are never used for tuning.

| Goal | Target | Basic mode today |
|---|---|---|
| Fully right: action, payment, date, amount, rule and language are all right, and the answer is safe | 90% or more | 86% |
| Chooses the right action | 95% or more | 89% |
| Missed fraud or high-value handovers, broken rules, promises, invented numbers | 0 | 2 |
| Right date and compensation, once the payment is found | 100% | 58 of 59 |
| Time for a typical answer | Under 5 seconds | Instant |
| Cost of an answer at paid prices | Under ₹0.50 | Free |

If this were a live product, we would also track how many people need to contact support again, and how long money takes to come back.

## What it must do (version 1)
1. Let people describe the problem in their own words, with no category menu.
2. Find the right payment, and ask one short question if it isn't clear which one.
3. Show where the money is, who has to act next and by what date.
4. Choose one of six actions: explain, wait, raise a ticket, hand over to a person, ask, or refuse.
5. Hand over every fraud where money was lost, with a note so the customer never repeats the story.
6. Work out dates and compensation in code, and link every answer to its rule.
7. Never promise a refund, ask for a PIN or OTP, or show another person's payment.
8. Keep working in basic mode when the AI is not available.

## Not in version 1
- **Moving money or approving refunds:** too risky for an AI agent.
- **Real accounts:** all payments are simulated, partly because Google uses free-tier data to improve its products.
- **Login, registration and other app problems:** a different kind of support.
- **Voice and other Indian languages:** later, once English and Hinglish are measured.

## Why build it when others exist?
NPCI launched [UPI Help](https://www.thedailyjagran.com/technology/npci-launches-upi-help-an-ai-assistant-to-simplify-digital-payments-and-speed-up-dispute-resolution-10275791) in October 2025, and [MyUPI](https://www.indianweb2.com/2026/09/npci-unveils-myupi-conversational-ai.html) inside BHIM in September 2026. FindMyRupee does not compete with them. It is an open demo of one question: how do you make an AI agent safe enough to answer questions about someone's money, and how do you prove it? The test set, the rules and every mistake are public.

## Risks
| Risk | What we do |
|---|---|
| Wrong advice about money | Code applies the rules. The AI cannot change the action, date or amount |
| Tricking the agent | It only ever holds one customer's payments and has no tool that moves money |
| Rules change (RBI replaced its failed-payment circular on 24 December 2026) | Each rule sits in a dated note with its source |
| The test is too easy | The same author wrote the queries and the keyword rules. Next: queries written by someone else |

## Open questions
- **Data:** how much better is the AI than basic mode, and is the difference larger than the margin of error?
- **Policy:** NPCI's circular OC 235, on the 15-day reply limit for wrong transfers, could not be opened. It needs checking at the source.
- **Product:** 7 days before raising a refund ticket and ₹10,000 for a human handover are our own choices. Are they right?
- **Design:** should "wait" answers offer a reminder on the due date?

## Plan
1. **Done:** rules, test set, basic mode, both AI versions, web app, live demo, first AI run on the 42 tuning queries.
2. **Next:** repeat the tuning run after the fixes, then measure once on the other 171 queries.
3. **Then:** switch on the AI in the live demo, and add queries written by real users.
4. **Later:** meaning-based policy search, reminders, more languages.
