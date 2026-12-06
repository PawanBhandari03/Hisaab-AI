# Hisaab-AI: project overview and build log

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

### What Track 1 requires, and where Hisaab-AI covers it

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

Farmers sell their crops through commission agents at wholesale markets. Every evening the agent's WhatsApp fills with voice notes in Marathi and Hindi, photos of weighbridge slips, handwritten sale notes and bank exports, and a clerk retypes them all to work out each farmer's payout. **Hisaab-AI** ("hisaab" = settling the accounts) reads those messages, matches them to the right farmer and buyer, checks the deal against the agent's rules and today's live government market price, and drafts the payout slip and a reply in the farmer's language. Unclear cases become questions; anything that moves money waits for the agent's approval.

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

## 4. Demo cases

| # | Input | Language | What it shows |
|---|---|---|---|
| M-01 | Text from a farmer on a new number asking for his payout | Hinglish | Messy name matched with confidence; payout slip drafted; ready for approval |
| M-02 | **Real** WhatsApp voice note: "Patil from Shirur, my onion came, when do I get paid?" | Marathi | Two Ramesh Patils fit; the crop he names picks one and says why; without a crop it **asks** instead of guessing |
| M-03 | Photo of a printed weighbridge slip | Marathi/English | OCR → net weight → arithmetic checked → lot found from the vehicle number |
| M-04 | **Real** photo of a handwritten sale chit: onion sold far below market | Hindi | **Held by a rule** (live Agmarknet price, buyer credit limit) once M-03's weight is in the books |
| M-05 | Buyer's bank CSV export | English | Payments matched to buyers; an unknown payer is flagged, not guessed |
| M-06 | Text asking the onion price | Marathi | Reply quotes live Agmarknet prices |
| M-07 | **Real** Hindi voice note: "I'm coming today with 35 bags of onion, vehicle MH17AB2290" | Hindi | Matched by name, village and phone; a new lot is opened |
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
    | M-02 | Question: which Ramesh Patil? (on Dec 5 the real voice note names the crop, which settles it) |
    | M-03 | Ready: weight recorded |
    | M-04 | Held: price 52% below median, and the buyer is over the credit limit |
    | M-05 | 3 of 4 bank credits matched |
    | M-06 | Ready: live-price reply |

- **Dec 3 (evening):** Redesigned the web app as six pages with a landing page and a shared design system (one spacing scale, so the spacing is the same on every page). Added the step-by-step case timeline, the approvals queue with KPIs, the ledger tabs, the market-price chart and the activity page. Wrote `walkthrough.md`.

- **Dec 4:**
  - **Self-check.** `scripts/selfcheck.py` runs the six demo messages on an in-memory ledger, approving in order, and asserts 27 results. All 27 pass.
  - **Measured farmer matching.** `scripts/eval_matching.py` uses a 50-farmer synthetic roster with real-world collisions and 125 messy queries per run (Devanagari, nicknames, WhatsApp spellings, father's names).
    - The first run found the agent was safe (0 wrong payments) but asked too often (35%). The reranker scores every "Anil … from Yeola" near 1.0, so the surname never broke the tie.
    - Added a spelling tie-break that ignores words of respect such as *bhau* and *ji*. It picks a farmer only when one name is clearly closer to what was written. Identical names, like the two Ramesh Patils, still ask.
    - Results on the set used while building: 98% right and 0% wrong.
    - Results on a fresh, unseen set (`--seed 21`): 100% right and 0% wrong. For comparison, the reranker alone pays the wrong farmer 26% of the time, and fuzzy string matching gets 90% right.
  - **Public demo mode** (`DEMO_MODE=1`):
    - per-visitor books, using a cookie;
    - saved SIE replies for the demo flows (`data/sie_cache/`, 49 replies, 60 KB);
    - a shared daily budget of live calls, so replies that quote today's prices still work;
    - a passcode for uploads and warm-up.

    Tested on a second port with an empty cache, using two simulated visitors.
  - **Visual pass.**
    - One line-icon set replaces the emojis.
    - Light sidebar and neutral grey palette.
    - Initials avatars with a channel badge.
    - Decision and check cards with coloured edges.
  - **README corrected.** PDF input is not supported, so it was removed from the Input line.

- **Dec 5: real recordings.** Pawan recorded two WhatsApp voice notes and photographed a handwritten sale chit; they replace the synthetic M-02 and M-04 and add M-07.
  - **Audio.** WhatsApp Opus/ogg made the speech service fail ("unexpected end of file"). Voice notes are now converted to 16 kHz mono WAV with ffmpeg (written to a temp file: piped WAV has no length header).
  - **Misheard words.** Whisper wrote शीरु for शिरूर and the reader wrote इरफान for इर्फान. A sound-alike comparison (ignores long/short vowels, nukta and half-letters) is used for villages and for the "is this value really in the message?" check. Tested on 12 spellings across 4 villages: each fits only its own.
  - **Intent.** "My onion came the day before yesterday, when do I get paid?" was read as an arrival. The intent definitions now say a money question wins, and the LLM reader sees them.
  - **A village read as a father's name** (राहूरी) is now treated as the village.
  - **Results.** M-02: both Ramesh Patils found; the crop he names (onion) picks F-101, shown with F-104; without the crop it still asks. M-04: the real chit reads ₹1,400/q, held for price and credit as before. M-07: Irfan Shaikh by name, village and phone; new lot of 35 bags.
  - `selfcheck.py`: 31/31. `eval_matching.py`: unchanged on both seeds, 0 wrong. Demo cache rebuilt (56 replies).

- **Dec 5: ready to host.** Render (free, sleeps after 15 min, about a minute to wake) and Railway (30-day trial with no sleeping, then a free plan) were compared; Hugging Face was ruled out. Added a `Dockerfile` (Python 3.12 + ffmpeg, demo mode on) that works on both. The server reads `HOST`/`PORT` from the host.
  - Found while testing the container: the saved replies for voice notes and photos were keyed on the converted audio/image, which differs by ffmpeg version (9.1 locally, 7.1 in the container), so the hosted demo missed them. They are now keyed on the original file's bytes.
  - Tested in Docker on this machine: with no keys, the voice notes, photos and payout replay from the shipped cache; with keys, all 7 messages give the expected result, approving M-03 moves M-04 to held, and an upload without the passcode is refused.

- **Dec 5: UI redesign, round 1 (landing page and workspace).** Pawan reviewed the pages and found the UI too plain and the logo inconsistent.
  - **Logo.** New mark: an open ledger book with a rupee coin and a tick. One lockup (icon, "Hisaab-AI" in Plus Jakarta Sans, tagline) now used in the landing nav, the app sidebar and the footer, so it looks the same everywhere.
  - **Landing page rewritten** (`web/index.html` + `web/landing.css`, standalone). Full-width dark nav; full-bleed dark hero with a phone chat and a payout receipt; "One inbox" section; the problem as a numbered list; a six-step flow diagram (model steps in green, plain-Python steps in gold, joined by a dashed line); the safety panel as a three-attempt timeline next to three aligned rows; live prices; models as a table of rows; comparison table; glossary with Devanagari words; scroll-in animation; mobile layout.
  - **Icons.** The generic line icons were replaced by a custom set drawn for the product (voice, chit, sheet, read, match, coin, stamp and so on).
  - **Workspace.** The agent's work is now shown step by step while it runs (six steps light up in turn, minimum 3.6 s so it reads well on video); inbox rows are compact (a dot for new, a badge only once processed); the payout slip is shown as a receipt; and a first visit with an untouched inbox processes M-01 and M-03 by itself so the desk is never empty.

- **Dec 5: UI redesign, round 2 (Pawan's feedback on the landing page).**
  - **Removed** what looked "AI-made": the grid background, floating chips, glows, gradients, the pill-shaped nav, the torn slip edge and the stats band.
  - **Nav bar** is now one constant solid dark green across the whole page, on every scroll position (it used to turn white).
  - **Hero:** the chat and the payout slip overlap as two cards (as in the first version Pawan preferred), with a small facts line instead of the band. The closing call to action is a flat solid panel.
  - **App pages flattened to match:** solid dark sidebar, flat buttons, neutral KPI tiles, no card shadows.
  - Remaining app-page feedback (Approvals, Ledger, Market prices, Activity) is to be given by Pawan page by page.

- **Dec 5: full check of every part.**
  - `selfcheck.py` 31/31. `eval_matching.py`: seed 21 is 100% right / 0% asked / 0% wrong; seed 7 is 98% right / 2% asked / 0% wrong.
  - A Playwright click-through of the local app covers all six pages, the first-visit run, the working animation, voice playback, approve / reject / re-run, the ledger tabs, prices for all five crops (chart, table, tooltip), activity, the typed and voice composer, reset, the warm-up endpoint and phone-width overflow: **64/64 passed, no JavaScript errors**. (A first run hit a 120 s test timeout on a brand-new voice upload because the model was cold; the app was fine and the timeout was raised.)
  - **Live site** (https://hisabai-oiap.onrender.com): landing page and its five price cards, all six pages, all seven messages process with the expected results, voice playback, an upload without the passcode gets 401, a wrong passcode gets 401, the right passcode lets a typed message through.
  - `walkthrough.md` rewritten as a tick-box check list for every page, with the live-site and local differences.

- **Dec 6: try-your-own-data.** For judges who test with their own data:
  - **Editable books:** the Ledger has **＋ Add farmer / buyer / lot** forms (`POST /api/books/*`). The agent matches messages against the new records straight away; in the public demo each visitor has a private copy. Tested: a new farmer and lot, then a Hinglish message about them is matched and answered.
  - **PDF input:** a PDF slip or note is read from its text layer if it has one, otherwise each page (up to 3) is rendered and read by the OCR model. Tested with a scanned weighbridge slip.
  - **Passcode shown on purpose:** `/api/demo` returns the passcode in demo mode; it is shown on the landing page and in the New message box and applied automatically.
  - **Intent:** a near tie between two intents (less than 0.10 apart) is no longer "confident", so the LLM reader decides. Fixed "mera paisa kab milega" being read as an arrival.
  - **Warm-up** now starts all models at once, automatically; **Reject** and the passcode use an in-page box instead of the browser `prompt()`; the prices page has a bigger chart with sorting, an allowed-price band, bars view, district summary and CSV download.

- **Dec 6: bigger books.** The sample data grew from 8 farmers, 3 buyers and 4 lots to **24 farmers, 8 buyers and 15 lots** (11 older lots, mostly paid) across 14 villages, 5 crops and 4 reply languages, so the Ledger looks like a real yard and judges' own messages have more to match against. No existing demo name, vehicle or bank name was touched. Selfcheck 31/31; demo cache rebuilt (56 replies); all seven messages re-verified.

- **Dec 6: submission material.** Pitch deck written (`Hisaab-AI-pitch-deck.pptx` and `.pdf`, 13 slides: problem, solution, product, the two hard cases, payout, safety, ten SIE models, real data, measured accuracy, bonus features, close). Demo video script written (`video-script.md`, about 3:45, covers name and team, the SIE models, APIs, data, what is different, and the bonus features). The video itself is next, after the narration voice is chosen.

- **Dec 6: final check and fixes.** Re-ran everything after the new features: selfcheck 31/31, browser click-through **65/65 with no JavaScript errors** (now also covers adding a farmer in the Ledger). Found and fixed: hovering the prices chart header threw an error; the Reset confirmation used the browser's `confirm()` box (can be blocked) and is now an in-page dialog that also replays the first-visit run; the workspace no longer errors if the books are reset while a case is open. Pitch deck data re-verified against the code and data files (corrected: 15 villages, and what bge-m3 does). Video script extended with a "why we are better than other teams" scene and the tech stack (about 4:30).

- **Dec 6: demo video made.** `Hisaab-AI-demo-video.mp4` (1920×1080, 4:48, about 43 MB, kept out of git). Recorded automatically from the app in demo mode with a visible cursor, one scene per section of `video-script.md`; narration by a free neural US male voice (edge-tts, `en-US-AndrewNeural`); intro and end cards and the proof slides come from the pitch deck; loudness normalised to −16 LUFS. Scene 7 uses a farmer that is not in the sample books, so the typed message matches only the one just added.
- **Dec 6: repo renamed to `PawanBhandari03/Hisaab-AI`** (https://github.com/PawanBhandari03/Hisaab-AI; the old name redirects). Deck, README and video end card use the new link. Video trimmed: the silent end of the bring-your-own-data scene was cut and the tech stack is now a card image instead of the website footer (now about 4:41).
- **Dec 6: renamed to Hisaab-AI; video redone.** The product name is now written "Hisaab-AI" (with a hyphen) in the app, landing page, docs, scripts, deck and video. The landing page now shows one section per full window. In the video the slow zoom on slides is replaced by a quick settle, the landing scenes jump section by section, and all scenes were re-recorded with the new logo. The live site URL (hisabai-oiap.onrender.com) is unchanged because the Render service name cannot be renamed without a new URL.

## 7. Next steps

1. ~~Public deployment~~ Done Dec 5: live on Render at https://hisabai-oiap.onrender.com. Tested: all 7 demo messages, voice notes play, uploads ask for the passcode.
2. ~~UI redesign (landing page and workspace)~~ Done Dec 5. App pages (Approvals, Ledger, Market prices, Activity) wait for Pawan's page-by-page feedback.
3. Pawan checks everything with `walkthrough.md` and reports anything wrong.
4. Demo video: script is ready; the screen recording is captured automatically from the live site, then edited with an intro, page titles, animations, a voiceover and an ending. The organisers allow 7 minutes at most; ours is about 3:45.
5. Submission form, when the organisers open it (deadline Dec 7).
6. After the hackathon: rotate the API keys that were shown in screenshots; optionally add a keep-alive ping so the free Render instance does not sleep during judging.
