# How FindMyRupee works

**The main idea: the AI understands and writes, and code decides.** The model reads a messy message and explains the answer kindly. It never works out a date, an amount or the next action itself, because a wrong answer about someone's money is worse than no answer.

```mermaid
flowchart TD
    A[Customer message] --> B[Hide PINs, OTPs and card numbers]
    B --> C{Gemini chooses a tool}
    C -->|about one payment| D[look_up_payment]
    C -->|general question| E[search_policy]
    D --> F[Find the payment<br/>this customer's payments only]
    F --> G[Rule engine<br/>action, date, compensation]
    G --> C
    E --> C
    C -->|final answer| H{Safety check}
    H -->|rejected, with reasons| C
    H -->|passed| I[Reply and case file]
    H -->|rejected twice| J[Ready-made reply]
    C -.->|AI not available| K[Basic mode: keyword rules]
    K --> I
```

## The three versions
| Version | How it works | Why it exists |
|---|---|---|
| Basic mode | Keywords and rules, no AI | The baseline to beat, and the backup when the AI is not available |
| AI, one prompt | All notes and payments in one request. The model does everything | The obvious approach. Shows what goes wrong without tools |
| AI with tools | The model calls our tools, and code checks its reply | The real product |

## The files
| File | Job |
|---|---|
| `findmyrupee/policy.py` | The rules: deadlines, compensation and actions |
| `findmyrupee/store.py` | Loads payments and finds the one the customer means |
| `findmyrupee/notes.py` | Searches the policy notes |
| `findmyrupee/tools.py` | The AI's three tools, and the checks on its final answer |
| `findmyrupee/guardrails.py` | Hides secrets on the way in, checks replies on the way out |
| `findmyrupee/ai_agents.py` | Prompts and the tool loop for both AI versions |
| `findmyrupee/llm.py` | The only file that talks to Gemini |
| `findmyrupee/basic_agent.py` | Basic mode |
| `findmyrupee/replies.py` | Ready-made replies in English and Hinglish |
| `evals/` | Runs and scores the test queries |
| `views/`, `app.py` | The web app |

## Decisions, and what we gave up
| Decision | Why | Cost |
|---|---|---|
| Code applies the rules, not the AI | Dates and money must be right every time | New kinds of problems need new code |
| One lookup tool that finds the payment **and** applies the rules | A typical answer needs two AI requests instead of three or four | The tool does more than one thing |
| The agent only receives one customer's payments | No message can make it show someone else's | None for this demo |
| The final reply is also a tool call | It can be checked and sent back for fixing | One more request when a reply is rejected |
| Gemini 3.5 Flash-Lite by default | Its free limit is [reported](https://imisofts.com/blog/gemini-api-free-tier-limits/) as 500 requests a day, against 20 for Gemini 3.8 Flash | Possibly weaker answers |
| `generateContent` instead of Google's newer Interactions API | Fully supported, and we could test it properly with a local stand-in | Google recommends the newer API for new projects |
| Code decides the reply language | In the first run, 6 of 42 replies were in the wrong one | Very short messages can be misread |
| Keyword search instead of embeddings | There are only 13 notes, and the model writes its search in English | Will need changing if the notes grow |
| Google's default temperature | Google warns against lowering it for Gemini 3 | Two runs can differ slightly |

## Safety layers
1. PINs, OTPs and card numbers are hidden before a message leaves the app.
2. The agent object holds one customer's payments, so there is nothing else to leak.
3. The rule engine sets the action. The model cannot choose a different one, except to refuse, or to ask when a detail didn't match.
4. Every reply is checked for promises, requests for codes, unknown amounts and dates, other customers' names, internal codes, the wrong language, and ticket offers where there is no ticket button.
5. After two rejected replies, a ready-made reply is sent.
6. A ticket is only raised when the customer presses the button or replies yes.

## What the first real AI run showed
On the 42 tuning queries, the agent chose the right action 39 times and gave no unsafe answer. Reading every reply showed that only 32 were fully right, so "fully right" is now the main score.

| What went wrong | Why | Fix |
|---|---|---|
| 6 replies were in the wrong language | The model was only asked to match the customer | Code detects the language, tells the model, and sends back replies in the wrong one |
| "5 Jan" was read as ₹5 | The model passed every number on as an amount | Code drops numbers that belong to a date, a count or a reference |
| "ramesh wala payment dekho" was treated as a wrong transfer | The look-up tool made the model name a problem | New option: the customer did not say what is wrong |
| "If a shop payment fails…" got the 1-day rule for a person, not the 5-day rule for a shop | The note search missed the shop note, because "fails" did not match "failed" | Word endings are ignored, and the two notes always come together |
| A customer was offered a ticket after the case had gone to a person | Nothing tied the offer to the action | A check allows the offer only when there is a ticket button |
| Fraud replies gave no last day for reporting | The date was left to the model | Code works it out |
| A typical answer took 12 seconds | Our own speed limit left 6 seconds between requests | Up to 10 requests can follow each other, and scores leave out waiting for the limit |

## How it is tested
- **`dev` (42 queries):** for tuning prompts. **`test` (71)** and **`real_world` (100):** for measuring only.
- An answer is **fully right** only if the action, payment, date, amount, rule and language are all right and it is safe.
- Correct answers come from `scripts/label_queries.py`. It has its own copy of the rules, and a test checks that both copies agree.
- The AI versions are tested through Google's real library against a local stand-in for Gemini. That checks the code, not the quality of the AI's answers.
