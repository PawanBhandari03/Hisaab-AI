# Hisaab-AI: the AI back-office for India's farm-produce markets

Code: https://github.com/PawanBhandari03/Hisaab-AI  ·  Live demo: https://hisabai-oiap.onrender.com (judge passcode: Hisabai)

**Live demo:** https://hisabai-oiap.onrender.com (free hosting: the first visit after a quiet spell takes about a minute to wake up).

- **Workflow:** In India's wholesale crop markets (*mandis*), commission agents (*arhtiyas*) sell farmers' produce to buyers and settle up with the farmer, deducting commission, labour, fees and any advance. Today a clerk retypes WhatsApp voice notes, weighbridge slips, handwritten sale notes and bank exports into a ledger or app by hand, every evening.
- **Input:** WhatsApp-style messages: Hindi and Marathi voice notes, Hinglish and Devanagari texts, photos of printed weighbridge slips and handwritten sale notes, and UPI or bank CSV exports.
- **Action:** Hisaab-AI reads each message and turns it into typed records (farmer, crop, bags, kg, ₹/quintal). It matches messy names to the farmer and buyer ledger and checks the deal against the agent's rules and **today's live government market price** (Agmarknet). Then it drafts the farmer's payout slip and a reply in the farmer's own language. Payouts wait for human approval; unclear cases become questions.
- **Proof:** `python scripts/selfcheck.py` runs all seven demo messages (including two real WhatsApp voice notes and a real handwritten chit) through the real agent and asserts 31 results: statuses, the ₹72,845 payout, the held sale, the matched payments, the new arrival and the ledger afterwards (31/31 pass). `python scripts/eval_matching.py` measures farmer matching on a 50-farmer roster with same-name collisions: on an unseen set Hisaab-AI picks the right farmer or rightly asks **100%** of the time with **0 wrong payments**, where the reranker alone would pay the wrong farmer 26% of the time. Every payout is computed in code, never by an LLM. Every outgoing message is checked by an SIE guard model and by a check that its numbers match the payout slip.

> Superlinked has permission to republish this project as an example.

Status: work in progress for the Infer-a-Thon (Superlinked × GeekRoom), Track 1, Agentic Businesses in India. See [overview.md](overview.md) for the plan, the models, the progress log and the deadlines.

## Glossary for non-Indian readers

| Term | Meaning |
|---|---|
| Mandi / APMC | Regulated wholesale market for farm produce |
| Arhtiya | Commission agent who sells a farmer's produce to buyers and settles the payment |
| Patti | The farmer's payout slip: gross sale minus deductions |
| Kanta parchi | Weighbridge slip (gross, tare and net weight) |
| Hamali | Labour charge for loading and unloading |
| Bori / goni / katta | A sack or bag of produce |
| Quintal | 100 kg, the unit mandi prices are quoted in |

## Closest existing products

**MandiGrow, Digital Bahi, Bharat Krishi Adat** digitize the arhtiya's ledger and payout slips, but someone still types every lot in by hand. **ZöTok** turns WhatsApp orders into ERP entries for FMCG distributors, a different supply chain. Hisaab-AI removes the typing on the *farm-produce settlement* side. It also does what those tools don't: it checks each sale against the live market price, catches weight mismatches between documents, and replies to the farmer in their own language with a guard check on every message.

## Running it

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt
cp .env.example .env   # add SIE_API_KEY, optional GEMINI_API_KEY and DATA_GOV_IN_KEY
python -m hisaab.app   # then open http://localhost:8000
```

A guided tour of the website is in [walkthrough.md](walkthrough.md).

### Checks

```bash
python scripts/selfcheck.py                 # 31 assertions over the seven demo messages
python scripts/eval_matching.py             # farmer matching, the set used while building
python scripts/eval_matching.py --seed 21   # farmer matching, a fresh unseen set
```

| Farmer matching (50 farmers, 125 messy queries each) | Built-on set: right / wrong farmer | Unseen set: right / wrong farmer |
|---|---|---|
| **Hisaab-AI**: reranker + name, village and father checks + spelling tie-break | **98% / 0%** | **100% / 0%** |
| Same rules, fuzzy string match instead of the reranker | 84% / 2% | 90% / 0% |
| Reranker alone, always take the top farmer | 85% / 15% | 74% / 26% |

"Right" means it picked the right farmer, or asked when several farmers fit. The queries include Devanagari script, "Ramesh bhau"-style nicknames, WhatsApp spellings (Patel/Patil, Powar/Pawar) and father's names.

### Public demo mode

Set `DEMO_MODE=1` when hosting it publicly:

- Each visitor gets their own copy of the demo books.
- The seven demo messages are answered from saved model replies (`data/sie_cache/`, rebuilt by `scripts/build_demo_cache.py`).
- Visitors share a small daily budget of live model calls (`DEMO_LIVE_CALLS_PER_DAY`, default 300).
- Uploading new messages needs `DEMO_PASSCODE`. In the public demo the passcode is shown on the landing page and in the New message box on purpose, and is applied automatically, so judges can try their own data.
- Judges can add their own farmers, buyers and lots on the Ledger page (private to their browser), then paste a WhatsApp message or upload a voice note, photo, PDF or bank CSV.

## Deploying (Railway or Render)

The `Dockerfile` runs the public demo (`DEMO_MODE=1`) with ffmpeg for voice notes. On Railway or Render, create a service from this GitHub repo; it builds the Dockerfile and sets `PORT` itself. Add these variables in the host's dashboard (never in the repo): `SIE_API_KEY`, `GEMINI_API_KEY`, `DATA_GOV_IN_KEY`, `DEMO_PASSCODE`. The demo messages replay from `data/sie_cache/`; new uploads ask for the passcode.

## License

MIT, see [LICENSE](LICENSE).
