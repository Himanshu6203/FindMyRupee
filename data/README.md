# About the data

**All people, shops and payments are made up.**

| File | What it holds |
|---|---|
| `users.csv` | 24 customers |
| `transactions.csv` | 113 payments |
| `test_queries.csv` | 113 queries written for this project with AI help: 42 for tuning (`dev`) and 71 held back (`test`) |
| `real_world_queries.csv` | 100 queries adapted from public complaints, research on UPI users and a few help articles, each with a link to its source |

About 7 in 10 queries are in English and the rest are in Hinglish. In the real-world set, 87 of 100 are in English.

- **Correct answers** are worked out by `scripts/label_queries.py` from the written rules. To add a query, add a line to `scripts/queries.txt` or `scripts/real_world.txt` and run the script again.
- **Real-world queries are not quotes.** The wording, names, dates and amounts were changed to protect people's privacy.
- `also_accept` lists a second action that is just as safe, for example refusing instead of explaining when someone asks whether to share an OTP.
- "Today" is fixed at 12 January 2027, so that the correct answers never change and both the old and the new fraud rules are tested.
