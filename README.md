# Hisaab AI: the AI back-office for India's farm-produce markets

- **Workflow:** In India's wholesale crop markets (*mandis*), commission agents (*arhtiyas*) sell farmers' produce to buyers and settle up with the farmer, deducting commission, labour, fees and any advance. Today a clerk retypes WhatsApp voice notes, weighbridge slips, handwritten sale notes and bank exports into a ledger or app by hand, every evening.
- **Input:** WhatsApp-style messages: Hindi and Marathi voice notes, Hinglish and Devanagari texts, photos of printed weighbridge slips and handwritten sale notes, PDF bills and UPI or bank CSV exports.
- **Action:** Hisaab AI reads each message and turns it into typed records (farmer, crop, bags, kg, ₹/quintal). It matches messy names to the farmer and buyer ledger and checks the deal against the agent's rules and **today's live government market price** (Agmarknet). Then it drafts the farmer's payout slip and a reply in the farmer's own language. Payouts wait for human approval; unclear cases become questions.
- **Proof:** `python scripts/selfcheck.py` runs the demo cases end to end and checks each status, amount and reply against the expected result. Every payout is computed in code, never by an LLM. Every outgoing message is checked by an SIE guard model and by a check that its numbers match the payout slip.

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

**MandiGrow, Digital Bahi, Bharat Krishi Adat** digitize the arhtiya's ledger and payout slips, but someone still types every lot in by hand. **ZöTok** turns WhatsApp orders into ERP entries for FMCG distributors, a different supply chain. Hisaab AI removes the typing on the *farm-produce settlement* side. It also does what those tools don't: it checks each sale against the live market price, catches weight mismatches between documents, and replies to the farmer in their own language with a guard check on every message.

## Running it

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv -r requirements.txt
cp .env.example .env   # add SIE_API_KEY, optional GEMINI_API_KEY and DATA_GOV_IN_KEY
python -m hisaab.app   # then open http://localhost:8000
```

## License

MIT, see [LICENSE](LICENSE).
