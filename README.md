# Hisaab-AI: the AI back office for India's farm-produce markets

Team **SoloDolo** (Pawan Bhandari, team leader) · Infer-a-Thon (Superlinked × GeekRoom) · Track 1, Agentic Businesses in India

| | |
|---|---|
| **Live demo** | https://hisabai-oiap.onrender.com (free hosting: the first visit after a quiet spell takes about a minute to wake up) |
| **Judge passcode** | `Hisabai` (also shown on the landing page and in the New message box, and applied automatically) |
| **Demo video** | https://youtu.be/bjVzjrCZBMA (4:41) |
| **Code** | https://github.com/PawanBhandari03/Hisaab-AI (MIT) |
| **Pitch deck** | [Hisaab-AI-pitch-deck.pdf](Hisaab-AI-pitch-deck.pdf) · [.pptx](Hisaab-AI-pitch-deck.pptx) |
| **Check it yourself** | [walkthrough.md](walkthrough.md): a 65-point check list, about 15 minutes |
| **Plan and build log** | [overview.md](overview.md) |

> Superlinked has permission to republish this project as an example.

## The problem

In India's wholesale crop markets (*mandis*), commission agents (*arhtiyas*) sell farmers' produce to buyers and settle up with the farmer, deducting commission, labour, fees and any advance. Every evening a clerk retypes WhatsApp voice notes, weighbridge slips, handwritten sale notes and bank exports into a ledger by hand. The work is slow, and one wrong farmer or one wrong number means someone is paid the wrong amount.

## What Hisaab-AI does

- **Input:** WhatsApp-style messages: Hindi and Marathi voice notes, Hinglish and Devanagari texts, photos of printed weighbridge slips and handwritten sale notes, PDFs, and UPI or bank CSV exports.
- **Action:** it reads each message into typed records (farmer, crop, bags, kg, ₹/quintal), matches messy names to the farmer and buyer ledger, and checks the deal against the agent's rules and **today's live government market price** (Agmarknet). It then drafts the farmer's payout slip and a reply in the farmer's own language.
- **Safety:** every payout is computed by plain code, never by an LLM. Nothing that moves money happens until a person approves. When it is unsure, it asks instead of guessing. Every outgoing message is checked by an SIE guard model and by a check that its numbers match the payout slip.

## How it works

```mermaid
flowchart LR
    A["WhatsApp inbox<br/>voice, photo, PDF, text, bank CSV"] --> B["1 Read<br/>Whisper, LightOnOCR"]
    B --> C["2 Understand<br/>GLiNER2.5-Decide, gliner2"]
    C --> D["3 Match to the books<br/>bge-m3, Qwen3-Reranker"]
    D --> E["4 Check rules<br/>live Agmarknet price, weights, credit"]
    E --> F["5 Settle<br/>payout computed in code"]
    F --> G["6 Reply<br/>madlad400, Hy-MT2, Qwen3Guard"]
    G --> H{"Person approves?"}
    H -- "approve" --> I[("Ledger updated")]
    H -- "reject / ask" --> J["Held with the reason"]
```

Steps 1 to 3 and 6 use specialised models on Superlinked's SIE. Steps 4 and 5 are ordinary Python, so the money maths is exact and auditable.

### Deciding between two farmers with the same name

```mermaid
flowchart TD
    Q["Name in the message"] --> R["Reranker scores every farmer in the books"]
    R --> S{"Score above the minimum?"}
    S -- "no" --> X["Ask: who is this?"]
    S -- "yes" --> T["Check first name, village, father's name, crop in the yard"]
    T --> U{"Top two candidates<br/>still too close?"}
    U -- "yes, nothing tells them apart" --> X
    U -- "no" --> V["Match, and show the evidence"]
```

### One case, end to end

```mermaid
sequenceDiagram
    participant F as Farmer
    participant H as Hisaab-AI
    participant S as SIE models
    participant P as Agmarknet
    participant A as Agent
    F->>H: Voice note in Marathi
    H->>S: Transcribe, extract fields, match farmer
    H->>P: Today's median price for the crop
    H->>H: Rules and payout computed in code
    H->>S: Translate the reply, safety-check it
    H->>A: Payout slip and reply, waiting for approval
    A->>H: Approve
    H->>F: Reply in the farmer's language
```

### The payout is arithmetic, not a model

For a lot of $q$ quintals at rate $r$ with $n$ bags:

```math
\text{gross} = q \cdot r,\qquad
b = \text{gross} - \tfrac{c}{100}\,\text{gross} - n\,(h + w),\qquad
\text{net} = b - \min\!\Big(\text{advance},\ \tfrac{a}{100}\,b\Big)
```

with commission $c = 6\%$, labour $h = ₹12$ per bag, weighing $w = ₹3$ per bag and an advance-recovery cap $a = 50\%$ (all in [data/rules.yaml](data/rules.yaml)). Example, LOT-0413: $30.20 \times 2950 = ₹89{,}090$, commission ₹5,345, labour and weighing $60 \times 15 = ₹900$, advance ₹10,000, so **₹72,845** goes to the farmer.

A sale is held for review when its rate $r$ is outside the band around the market median $m$:

```math
0.75\,m \;\le\; r \;\le\; 1.40\,m
```

## The ten SIE models

| Step | Model | Job |
|---|---|---|
| Read voice | `openai/whisper-large-v3-turbo` | Marathi, Hindi and Hinglish speech to text |
| Read photos | `lightonai/LightOnOCR-3-4B` | Printed slips and handwriting |
| Understand | `fastino/GLiNER2.5-Decide` | What does the sender want? |
| Extract | `fastino/gliner2-large-v1` | Farmer, crop, bags, rate |
| Match | `Qwen/Qwen3-Reranker-4B` | Which farmer is this? |
| Match | `BAAI/bge-m3` | Crop names across scripts and spellings |
| Reply | `google/madlad400-3b-mt`, `tencent/Hy-MT2-1.8B` | Reply in the farmer's language |
| Guard | `Qwen/Qwen3Guard-Gen-4B` | Moderates every outgoing message |
| Reader | `Qwen/Qwen3.8-27B-FP8` | Decides unclear intents |

If an SIE model is unavailable, a Gemini model takes over the reading step. Live prices come from data.gov.in (Agmarknet), cached for 3 hours with a saved snapshot as backup.

## Measured accuracy

`python scripts/eval_matching.py` measures farmer matching on a 50-farmer roster with same-name collisions (125 messy queries per run). "Right" means it picked the right farmer, or asked when several farmers fit.

| Method | Built-on set: right / wrong farmer | Unseen set (seed 21): right / wrong farmer |
|---|---|---|
| **Hisaab-AI**: reranker + name, village and father checks + spelling tie-break | **98% / 0%** | **100% / 0%** |
| Same rules, fuzzy string match instead of the reranker | 84% / 2% | 90% / 0% |
| Reranker alone, always take the top farmer | 85% / 15% | 74% / 26% |

The queries include Devanagari script, "Ramesh bhau"-style nicknames, WhatsApp spellings (Patel/Patil, Powar/Pawar) and father's names. `python scripts/selfcheck.py` runs all seven demo messages (two real WhatsApp voice notes and a real handwritten chit among them) through the real agent and asserts 31 results (31/31 pass).

## Try it

### On the live site (no setup)

1. Open https://hisabai-oiap.onrender.com. If it was asleep, wait about a minute.
2. Press **Open the agent desk**. The passcode `Hisabai` is applied for you.
3. Click a message in the inbox, then **Process with Hisaab-AI**. Or press **Process inbox** for all seven.
4. Open **Approvals** to approve or reject, **Ledger** to see the books, **Market prices** for the live chart, **Activity** for the audit trail.
5. **Use your own data:** on **Ledger**, add your own farmers, buyers and lots (private to your browser). Then press **New message** and paste a WhatsApp message, or upload a voice note, photo, PDF or bank CSV.
6. **Reset demo data** in the sidebar puts everything back.

The full check list is in [walkthrough.md](walkthrough.md).

### On your own computer

You need Python 3.12 and, only for voice notes, `ffmpeg` on your PATH.

```bash
git clone https://github.com/PawanBhandari03/Hisaab-AI.git
cd Hisaab-AI
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                    # then fill in the keys below
python -m hisaab.app                    # open http://localhost:8000
```

**No keys? Run the demo mode.** The seven demo messages replay from saved model replies, so this works offline:

```bash
DEMO_MODE=1 DEMO_PASSCODE=Hisabai python -m hisaab.app      # Windows PowerShell: $env:DEMO_MODE=1; $env:DEMO_PASSCODE="Hisabai"; python -m hisaab.app
```

| Variable | Needed for |
|---|---|
| `SIE_API_KEY` | Live Superlinked SIE model calls (required for new messages outside demo mode) |
| `GEMINI_API_KEY` | Optional fallback reader |
| `DATA_GOV_IN_KEY` | Optional live Agmarknet prices (a saved snapshot is used without it) |
| `DEMO_MODE=1` | Public hosting: per-visitor books, saved replies, daily live-call budget |
| `DEMO_PASSCODE` | The passcode needed to send new messages in demo mode |
| `DEMO_LIVE_CALLS_PER_DAY` | Shared daily budget of live model calls (default 300) |

### Checks

```bash
python scripts/selfcheck.py                 # 31 assertions over the seven demo messages
python scripts/eval_matching.py             # farmer matching, the set used while building
python scripts/eval_matching.py --seed 21   # farmer matching, a fresh unseen set
python scripts/run_inbox.py                 # process the demo inbox from the command line
```

## Public demo mode

With `DEMO_MODE=1` (what the live site runs):

- Each visitor gets their own copy of the demo books (a `hisaab_session` cookie).
- The seven demo messages are answered from saved model replies in `data/sie_cache/` (rebuilt by `scripts/build_demo_cache.py`).
- New messages need the passcode. It is shown on the landing page and in the New message box on purpose, and is applied automatically, so judges can try their own data.
- All visitors share a small daily budget of live model calls, so the demo cannot run up a bill.

## Deploying (Render or Railway)

The [Dockerfile](Dockerfile) runs the public demo with ffmpeg for voice notes. Create a service from this GitHub repo; it builds the Dockerfile and sets `PORT` itself. Add `SIE_API_KEY`, `GEMINI_API_KEY`, `DATA_GOV_IN_KEY` and `DEMO_PASSCODE` in the host's dashboard (never in the repo).

## Project layout

```
hisaab/         the agent: ingest, understand, match, rules, prices, reply, pipeline, ledger, web app
web/            the website: landing page and five app pages (plain HTML, CSS and JavaScript)
data/           sample books (24 farmers, 8 buyers, 15 lots), rules.yaml, the seven demo messages,
                saved model replies (sie_cache/) and a price snapshot
scripts/        selfcheck, matching evaluation, demo-cache builder, sample and price tools
overview.md     plan, models, build log, deadlines
walkthrough.md  how to check every part
video-script.md the demo video script
```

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

**MandiGrow, Digital Bahi, Bharat Krishi Adat** digitize the arhtiya's ledger and payout slips, but someone still types every lot in by hand. **ZöTok** turns WhatsApp orders into ERP entries for FMCG distributors, a different supply chain. Hisaab-AI removes the typing on the *farm-produce settlement* side. It also checks each sale against the live market price, catches weight mismatches between documents, and replies to the farmer in their own language with a guard check on every message.

## License

MIT, see [LICENSE](LICENSE).
