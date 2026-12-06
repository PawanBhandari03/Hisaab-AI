# Hisaab-AI: demo video script

Target length: about 4 minutes 30 seconds (the organisers allow 7 minutes at most; shorter is better). Voice: male, American English, calm and clear. About 680 spoken words.

Each scene has the **screen** (what is recorded) and the **voiceover** (what is said). Text in the voiceover is final.

---

## 1. Who we are and the problem (0:00 – 0:25) · landing page, hero

**Screen:** the landing page top, slow zoom on the chat and the payout slip.

**Voiceover:**
Hi, I'm Pawan Bhandari, and this is Hisaab-AI, built by Team SoloDolo for Infer-a-Thon, Track One: Agentic Businesses in India. Every evening, a commission agent in an Indian mandi gets a flood of WhatsApp: voice notes in Marathi and Hindi, photos of handwritten chits and weighbridge slips, bank exports. A clerk retypes all of it to work out what each farmer is owed. Hisaab-AI does that work, and it is live right now.

## 2. How it works (0:25 – 0:50) · landing page, "How it works" and "Safety"

**Screen:** scroll to the six-step flow, then the safety section.

**Voiceover:**
Every message goes through six steps. Read, understand, match, check the rules, settle the payout, and reply. The green steps use ten models on Superlinked's SIE: Whisper for speech, LightOn OCR for handwriting, GLiNER for intent and fields, a reranker for matching, madlad and Hy-MT for translation, and Qwen3Guard to check every reply. The gold steps are plain Python. The AI reads and proposes. Code does the money. A person approves.

## 3. A Hinglish text becomes a payout (0:50 – 1:15) · Workspace, M-01

**Screen:** open the Workspace (it processes M-01 by itself with the six-step animation). Open M-01, scroll to the payout slip and the Hindi reply.

**Voiceover:**
Here is the agent desk. A farmer writes from a new number: "Sanju bhau, Junnar wala, when do I get my money?" The agent finds Sanjay Kale from the nickname and the village, and works out the payout slip line by line: sale value, six percent commission, labour, weighing, and the advance he already took. Net, seventy-two thousand eight hundred forty-five rupees, with a reply drafted in Hindi.

## 4. A real Marathi voice note (1:15 – 1:50) · Workspace, M-02

**Screen:** open M-02, press play briefly, process it, scroll to "Match to the books" showing both Ramesh Patils.

**Voiceover:**
This is a real voice note we recorded in Marathi. Whisper misspells the village, but sound-alike matching still finds Shirur. There are two farmers called Ramesh Patil. He says "kanda," onion, and only one of them has onion in the yard, so the agent picks him and shows why. If he had not named a crop, the agent would ask instead of guessing. We measured that: on a fresh set of one hundred twenty-five messy messages, Hisaab paid zero wrong farmers. The reranker alone got thirty-two wrong.

## 5. A handwritten chit is held (1:50 – 2:25) · Workspace, M-03 then M-04

**Screen:** open M-03, process, approve it from Approvals. Back to M-04, **Re-run**, show the handwriting and the red "Held by a rule" banner.

**Voiceover:**
Now a photo of a printed weighbridge slip, read by OCR, and checked: gross minus tare equals net, and the kilos per bag make sense. Approving it puts the weight in the books. Next, a real handwritten chit in Devanagari. The OCR reads lot four-twelve, forty bags, fourteen hundred rupees a quintal. The agent compares that with today's live Agmarknet price, and it is forty-four percent below the market. The buyer would also go over his credit limit. So the sale is held, and there is no approve button.

## 6. Approvals, ledger, prices, activity (2:25 – 2:55) · Approvals, Ledger, Prices, Activity

**Screen:** Approvals (approve, then reject with a reason in the dialog), Ledger (lot becomes paid, advance recovered), Prices (chart, sort, allowed band), Activity (replies and audit log).

**Voiceover:**
Nothing reaches the books or a farmer until a person approves. Approving updates the ledger: the lot is paid, and the advance is recovered. Rejecting asks for a reason. The prices page shows the live government data behind the price rule, with the allowed band, and the activity page keeps an audit trail of who did what and every reply that went out.

## 7. Bring your own data (2:55 – 3:25) · Ledger "Add farmer", then New message

**Screen:** Ledger, **＋ Add farmer** (a new farmer), then **New message** with a typed Hinglish message and the passcode note, then a PDF upload.

**Voiceover:**
And you can use your own data. Add a farmer, a buyer, or a lot in the ledger. Then paste a WhatsApp message, or upload a voice note, a photo, a PDF, or a bank export. The judge passcode is shown right there and applied for you. The sample books hold twenty-four farmers, eight buyers and fifteen lots, with real voice notes and a real handwritten chit.

## 8. Why this is different from other solutions (3:25 – 4:10) · landing "Safety", then the deck's accuracy slide and "Beyond the brief" slide

**Screen:** the safety panel, then the deck slide with the accuracy chart (three methods side by side), then the deck slide listing the extras.

**Voiceover:**
Many teams will tackle this same problem, so here is what sets Hisaab-AI apart. First, it is built on real messages, not clean samples: real voice notes and real handwriting. Second, it is measured. On a fresh set of one hundred twenty-five messy queries it paid zero wrong farmers, and it asks when it should, while the reranker alone paid thirty-two wrong. Third, the rules decide in code, using live government prices and buyer credit, so money is never a model's guess. Fourth, we caught real translation mistakes, like onion turned into garlic, and block them before they reach a farmer. And it is a complete, deployed product: approvals, an audit log, your own data, PDF input, and a demo that costs nothing to run. Thirty-one automatic checks and the browser tests all pass.

## 9. Tech and close (4:10 – 4:30) · tech stack cards, then the closing title card

**Screen:** a card image of the tech stack (SIE models, FastAPI, data.gov.in, Gemini, Docker and Render), then the closing title card with the live link, GitHub link (github.com/PawanBhandari03/Hisaab-AI) and passcode.

**Voiceover:**
Under the hood: Python and FastAPI, ten models on Superlinked's SIE, live prices from data dot gov dot in, and a Gemini fallback, packaged with Docker and deployed on Render, open source under MIT. Hisaab-AI: safe where it must be exact, flexible where messages are messy. Thank you.

---

## What the video must make clear (checklist)

- [x] Name and team: Pawan Bhandari, Team SoloDolo (scene 1)
- [x] What we built, and the problem (scenes 1, 2)
- [x] The SIE models used (scene 2)
- [x] Tech stack and APIs: Python, FastAPI, Docker, Render, SIE, Agmarknet (data.gov.in), Gemini fallback (scene 9)
- [x] Real inputs and sample data size (scenes 4, 5, 7)
- [x] How we are better than other teams on the same problem: real inputs, measured accuracy (0 wrong vs 32 for the reranker alone), asks instead of guessing, rules in code with live prices, translation safety, a complete deployed product (scenes 4, 5, 8)
- [x] Bonus: live deployment, bring your own data, PDF, real recordings, audit log (scenes 6, 7, 8, 9)
- [x] UI tour: workspace, approvals, ledger, prices, activity (scenes 3 to 6)

## Production notes

- Screen recordings are captured automatically from the live site at 1920×1080 and paced to the voiceover.
- Added in editing: an intro title card, a lower-third caption per scene (page name), a quick settle-in on slides, and an end card with the live link, GitHub link and passcode.
- Music: a quiet background track at low volume, ducked under the voice.
