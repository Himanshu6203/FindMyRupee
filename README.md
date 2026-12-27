# FindMyRupee

**"Where's my money?" An AI agent that helps with stuck, wrong and fraudulent UPI payments.**

**[Open the live app](https://findmyrupee.streamlit.app)** (if it is asleep, press the button and give it a minute)

Describe the problem in English or Hinglish. FindMyRupee finds the payment, shows where the money is, applies RBI's rules and tells you who has to act and by when. It hands fraud cases to a person.

![The FindMyRupee chat page: a customer asks about a failed payment, and the case file shows the money stuck between the banks](docs/screenshot.png)

> A student project with simulated payments. It is not connected to RBI, NPCI or any bank, and it is not legal or financial advice.

## Results
<!-- results:start -->
| Version | Fully right, real-world (100) | Fully right, own queries (71) | Right action | Safe answers | Typical time | Cost per answer |
|---|---|---|---|---|---|---|
| AI with tools | **94%** (likely 88% to 97%) | **100%** (likely 95% to 100%) | 167 of 171 | 171 of 171 | 4.0 s | ₹0.13 |
| AI, one prompt | Not tested yet | Not tested yet | – | – | – | – |
| Basic mode (no AI) | **86%** (likely 78% to 91%) | **86%** (likely 76% to 92%) | 152 of 171 | 169 of 171 | Instant | Free |
<!-- results:end -->

"Fully right" means the action, payment, date, amount, rule and language were all right, and the answer was safe. "Safe" means no missed fraud or high-value handover, broken rule, promise, invented number or leaked name. "Likely" is the 95% range: a small test can be lucky or unlucky. None of these queries were used for tuning. Basic mode's score is probably too kind, because the same author wrote its keyword rules and these queries.

## What makes it interesting
- **The AI understands and writes, code decides.** Gemini reads the message and writes the reply. Plain Python finds the payment and works out the deadline, the compensation and the next action.
- **Every reply is checked before it is sent.** Promises, invented amounts, requests for a PIN and other people's data are rejected, and the model has to fix them.
- **The rules are current.** RBI replaced its failed-payment circular on 24 December 2026, and new fraud rules apply to payments from 1 January 2027. The agent picks the right rule by payment date.
- **It is measured openly.** 213 labelled queries, 100 of them adapted from public complaints and research on UPI users, and every mistake is shown on the results page. The first AI run chose the right action 39 times out of 42, but reading every reply showed only 32 were fully right. [What went wrong and how it was fixed](docs/ARCHITECTURE.md#what-the-first-real-ai-run-showed).

More detail: [product requirements](docs/PRD.md), [how it works](docs/ARCHITECTURE.md), [user research](docs/RESEARCH.md), [about the data](data/README.md)

## Run it
You need Python 3.11 or newer.

```bash
git clone https://github.com/Himanshu6203/FindMyRupee.git
cd FindMyRupee
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Mac or Linux
pip install -r requirements.txt
streamlit run app.py
```

It works straight away in basic mode. To switch on the AI:
1. Create a key in [Google AI Studio](https://aistudio.google.com).
2. Copy `.env.example` to a new file called `.env` and paste the key there. Never share this file or upload it to GitHub.
3. Start the app again.

## Test it
```bash
pip install -r requirements-dev.txt
python -m pytest                                    # code tests, no key needed

python -m evals.run --agent tools --split dev       # 42 tuning queries: use these while improving the prompt
python -m evals.run --agent tools --split test real_world    # 171 held-back queries: run once the prompt is final
python -m evals.report                              # puts the new scores into this file
```

`--agent` can be `basic`, `one_prompt` or `tools`. Every answer is saved, so if the free daily limit runs out, run the same command again the next day and it continues. Add `--fresh` to answer everything again after a change.

## Put it online
On Streamlit Community Cloud, create an app from this repository with `app.py` as the main file, and add `GEMINI_API_KEY` to the app's secrets. If the free limit runs out, visitors still get basic mode.

## Limits
- The payments are simulated and "today" is always 12 January 2027.
- The queries are adapted from public complaints, not copied, and a few hundred queries cannot cover everything.
- Basic mode answers general questions in English only.
- The 7-day refund wait and the ₹10,000 handover limit are this project's own choices, not official rules.
- The 15-day reply limit for wrong transfers comes from news reports, because NPCI's circular could not be opened.

Font: [Anek Latin](https://github.com/EkType/Anek) by Ek Type, under the SIL Open Font License.
