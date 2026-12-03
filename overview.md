# Hisaab AI: project overview and build log

A living document: what we are building, how, with which models and tools, the deadlines, and what has been done so far.

## 1. The hackathon

- **Event:** Infer-a-Thon by Superlinked × GeekRoom (online, global).
- **Track:** 1, Agentic Businesses in India.
- **Team:** solo (Pawan Bhandari).
- **Hard rule:** must use SIE (Superlinked Inference Engine). We use SIE Serverless.

| Date | What |
|---|---|
| Dec 5, 11:59 PM IST | Kiro credits form closes (fill with the repo link + progress) |
| **Dec 7** | **Project submission deadline** (submission form shared by organizers) |
| Dec 12 | Mentoring round for shortlisted teams |
| Dec 20 | Final judging (top 5 teams per track) |

### What Track 1 requires, and where Hisaab AI covers it

| Requirement | How we meet it |
|---|---|
| Use SIE | 8+ SIE models: whisper, LightOnOCR, gliner2, GLiNER2.5-Decide, bge-m3, Qwen3-Reranker, Hy-MT2 / madlad translation, Qwen3Guard, Qwen3.8-27B |
| ≥3 input formats, ≥2 languages | Voice notes, photos (printed and handwritten), text, PDF, UPI/bank CSV · Hindi, Marathi, Hinglish, English |
| Structured records | Typed fields: farmer, village, crop, bags, kg, ₹/quintal, date, slip number |
| Match messy names with confidence, say when unsure | Embedding + reranker + deterministic name/village check; two close candidates → asks |
| Make the call using rules and history, explain why | Rules engine in code: live price check, weight reconciliation, advance recovery, buyer credit |
| Reply in the sender's language, guard every message, money waits for approval | Template + SIE translation + number check + SIE guard; every payout goes to an approval queue |
| Structured JSON output | Every case exports a JSON record alongside the messages |
| Demo: 5 cases, 1 messy match, 1 ask, 1 rule hold, final output | See section 4 |

## 2. The idea in one paragraph

Farmers sell their crops through commission agents at wholesale markets. Every evening the agent's WhatsApp fills with voice notes in Marathi and Hindi, photos of weighbridge slips, handwritten sale notes and bank exports, and a clerk retypes them all to work out each farmer's payout. **Hisaab AI** ("hisaab" = settling the accounts) reads those messages, matches them to the right farmer and buyer, checks the deal against the agent's rules and today's live government market price, and drafts the payout slip and a reply in the farmer's language. Unclear cases become questions; anything that moves money waits for the agent's approval.

## 3. Architecture

```
message (text / voice / photo / PDF / CSV)
  │
  ├─ ingest      whisper-large-v3-turbo (voice) · LightOnOCR-3-4B (photos, PDFs) · CSV parser
  ├─ understand  digit normalisation (४० → 40) · Hy-MT2 to English · gliner2 field extraction
  │              GLiNER2.5-Decide intent (arrival / weighbridge / sale / payment / query)
  │              Qwen3.8-27B (SIE) as fallback reader; Gemini optional fallback
  ├─ match       bge-m3 + Qwen3-Reranker over farmer, buyer and commodity masters
  │              + token check on name and village → confident match, or a question
  ├─ decide      rules engine in plain Python: money maths, weight reconciliation,
  │              live Agmarknet price check, advance recovery, buyer credit limit
  ├─ reply       per-language template for amounts · translation for the explanation ·
  │              number and crop check on the final text · Qwen3Guard verdict
  └─ approve     approval queue in the web app · audit log of every step · JSON export
```

- **Backend:** Python 3.12, FastAPI, `sie-sdk`.
- **Frontend:** a multi-page web app served by the backend (plain HTML, CSS and JavaScript, no build step). One design system (`web/style.css`) and one shared shell (`web/common.js`) are used on every page:

  | Page | File | What it shows |
  |---|---|---|
  | `/` | `index.html` | Landing page: the problem, how it works, the safety story, live prices, models, comparison, glossary |
  | `/app` | `app.html` + `workspace.js` | Inbox with filters; each case as a step-by-step timeline (read → understand → match → checks → patti → reply), plus the model-call trace and the JSON |
  | `/approvals` | `approvals.html` + `approvals.js` | The approval queue with amounts and the exact reply; cases that need a person |
  | `/ledger` | `ledger.html` + `ledger.js` | Lots, farmers (advances) and buyers (credit used) |
  | `/prices` | `prices.html` + `prices.js` | Agmarknet range-and-dot chart per market, hold band, table view |
  | `/activity` | `activity.html` + `activity.js` | Replies sent and the audit log |

  How to click through it: see [walkthrough.md](walkthrough.md).
- **Data:** synthetic but realistic farmers, buyers, lots and advances (`data/`), plus live Agmarknet prices via data.gov.in, cached with the fetch time.
- **Caching:** every SIE response is cached on disk by model and input, so re-runs and demo recordings don't spend credits.
- **Secrets:** `.env` only (git-ignored). Keys never reach the browser.

## 4. Demo cases (planned)

| # | Input | Language | What it shows |
|---|---|---|---|
| 1 | Hinglish text from a farmer asking for his payout | Hinglish | Messy name matched with confidence; payout slip drafted; ready for approval |
| 2 | Voice note: "Patil from Shirur, where is my money?" | Marathi | Two farmers fit → **asks instead of guessing** |
| 3 | Photo of a printed weighbridge slip | Marathi/English | OCR → net weight → reconciled against the sale note |
| 4 | Handwritten sale note: onion sold far below today's market price | Hindi | **Held by a rule**: live Agmarknet price check |
| 5 | Buyer's UPI/bank CSV export | English | Payment matched to the buyer's bill; releases the farmer payout |
| + | Translation slip caught: the model turned "onion" into "garlic" | Marathi | The reply check blocks the wrong message before it is sent |

## 5. Findings from testing SIE (Dec 3)

| Test | Result | Design decision |
|---|---|---|
| gliner2 on Hinglish text | Name, crop, bags and rate extracted | Use directly |
| gliner2 on Devanagari text | Only the rate extracted | Translate to English first, then extract |
| Qwen3-Reranker name match | Right farmer 0.999, but a similar name 0.957 | Add a name/village token check and a margin; ask when close |
| madlad → Marathi | Translated "onion" as "garlic" (लसूण) | Never trust translation for amounts or crops; check them in code |
| Hy-MT2 → Marathi | Correct (कांदे), 96 s cold start | Main translator; warm up before the demo |
| Qwen3Guard | `Safety: Safe` in 0.4 s | Guard every outgoing message |
| LightOnOCR-3 on a printed Marathi/English weighbridge slip | Every field and number correct (25 s cold) | Printed slips and PDFs are a safe input |
| Qwen3.8-27B on SIE | JSON answer in 0.6 s | Main LLM (Gemini was overloaded at test time; kept as a fallback) |
| Agmarknet API | Live onion prices for Maharashtra markets | Real data for the price rule |

## 6. Progress log

- **Dec 3:** Read the problem statements and chose Track 1. Researched existing products (MandiGrow, Digital Bahi, ZöTok, farmer chatbots) and picked the commission-agent angle, which no one we found is building with AI. Set up the repo, `.env`, and a Python 3.12 environment with `sie-sdk`. Tested SIE models (table above) and generated a synthetic weighbridge slip (`scripts/make_slip.py`).

- **Dec 3 (later):** Built the full agent: ingest, understand, match, rules, patti, reply and pipeline modules, with six demo messages (M-01 to M-06) and a FastAPI backend.
  - What testing fixed:
    - **Translation.** The replies kept failing in different ways. madlad turned *onion* into *garlic*, *bags* into *kg* and *Kale* into *कल*. Hy-MT2 left *onion* in English. The translation source now uses local-script names and crop words. Each attempt is checked (numbers, crop, names, script and English words left over) and then given an LLM meaning check, with a reviewed template as the last fallback.
    - **Matching.** A similar first name could pass as a match (Suresh for Ramesh), so a first-name filter was added.
    - **Guard.** Qwen3Guard is now run in response-moderation mode: *Controversial* means a person must review the reply, not that it is blocked.
    - **Robustness.** A gliner2 server error no longer stops a case. For Devanagari text, the LLM's intent wins when it disagrees with the intent model.
    - **Prices.** An Agmarknet record of ₹10 per quintal skewed the price range, so the range now uses the 10th to 90th percentile.
  - Verified results:

    | Case | Result |
    |---|---|
    | M-01 | Ready: ₹72,845 to Sanjay Kale |
    | M-02 | Question: which Ramesh Patil? |
    | M-03 | Ready: weight recorded |
    | M-04 | Held: price 52% below median, and the buyer is over the credit limit |
    | M-05 | 3 of 4 bank credits matched |
    | M-06 | Ready: live-price reply |

- **Dec 3 (evening):** Redesigned the web app as six pages with a landing page and a shared design system (one spacing scale, so the spacing is the same on every page). Added the step-by-step case timeline, the approvals queue with KPIs, the ledger tabs, the market-price chart and the activity page. Wrote `walkthrough.md`.

## 7. Next steps

1. `scripts/selfcheck.py`: assert the expected result of every demo case (the README "Proof").
2. Real voice notes (Hindi, Marathi) and a handwritten note recorded by Pawan, replacing the synthetic M-02 and adding a Hindi arrival.
3. A measured number for the demo: name-match accuracy with and without the reranker.
4. Public deployment with a demo mode, so visitors don't spend SIE credits.
5. Demo video, README polish, submission (deadline Dec 7).
