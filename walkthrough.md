# Walkthrough: how to check every part of Hisaab-AI

Use this file to test the whole product, page by page. Each section ends with a **Check** list: tick the boxes as you go. The full tour takes about 20 minutes.

Words used below:

- **mandi**: a wholesale crop market.
- **arhtiya**: the commission agent who sells a farmer's crop.
- **patti**: the farmer's payout slip.
- **quintal**: 100 kg.
- **case**: what the agent builds for one message (what it read, understood, matched, checked and decided).

---

## 0. Two ways to open it

| | Live site | On your computer |
|---|---|---|
| Address | https://hisabai-oiap.onrender.com | http://localhost:8000 |
| Needs | nothing | Python 3.12, the keys in `.env` |
| Models | the seven demo messages replay saved model replies, so they work with no passcode | live SIE calls |
| Uploads and warm-up | ask for the **demo passcode** (the `DEMO_PASSCODE` value in the Render settings) | no passcode |
| Your changes | private to your browser (a cookie); **↺ Reset demo data** clears them | one shared copy |

**Live site:** it sleeps after 15 idle minutes. The first visit can take about a minute to wake; later pages are fast. Open it a minute before you start.

**On your computer:**

```bash
uv venv --python 3.12 .venv          # once
.venv\Scripts\activate               # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt      # once
python -m hisaab.app
```

Copy `.env.example` to `.env` first and fill in `SIE_API_KEY` and `DATA_GOV_IN_KEY` (`GEMINI_API_KEY` is optional). You also need `ffmpeg` on your PATH for voice notes.

**To start over at any time:** click **↺ Reset demo data** at the bottom of the sidebar.

---

## 1. Landing page (`/`)

Scroll from top to bottom.

1. **Nav bar:** one solid dark green bar across the page. It stays the same colour as you scroll. The logo (a ledger with a rupee coin and a tick), *How it works*, *Safety*, *Prices*, *Models*, and **Open the agent desk →**.
2. **Hero:** the headline, two buttons, and a phone chat overlapping a payout slip. The chat is a real Whisper transcript of a Marathi voice note and the agent's reply. The slip shows *Patti · LOT-0413 · ₹72,845*. A small line of facts sits under the buttons.
3. **What it reads:** voice notes, photos of chits, bank sheets, chat text.
4. **The problem:** three numbered points.
5. **How it works:** six steps joined by a dashed line. Green steps use an SIE model; gold steps are plain Python rules.
6. **Safety:** a real translation failure seen in testing (a model turned *onion* into *garlic*). The agent rejects it and uses a reviewed template.
7. **Live prices:** five crop cards with today's Agmarknet price. Click one to open it on the Prices page.
8. **Models** (a table), **comparison** (table), **glossary** (with Devanagari words), then the final call to action and footer.

**Check**

- [ ] The nav bar never changes colour while scrolling.
- [ ] The logo looks the same as in the app sidebar.
- [ ] Sections slide in as you scroll; nothing overlaps or is cut off.
- [ ] The five price cards show numbers (not "unavailable").
- [ ] Every **Open the agent desk** button goes to `/app`.
- [ ] On a phone (or a narrow browser window) there is no sideways scrolling.

---

## 2. Workspace (`/app`): the main demo

On the left is the **inbox** with filter chips (All, New, Ready, Questions, Held, Approved). On the right is the open case. The green strip under the title is a **live price ticker** (today's median price for five crops, from data.gov.in).

### First visit

The first time you open the Workspace in a browser tab with an untouched inbox, it **processes M-01 and M-03 by itself**, with the working animation, so the desk is never empty. (It does this once per tab; **Reset demo data** and a new tab trigger it again.)

### The working animation

While a message is processed, a six-step panel lights up in turn: Read → Understand → Match to the books → Check the rules → Settle the payout → Reply and guard. Each step names its model. It lasts at least 3.6 seconds so it can be watched.

### Process

- Click a message, then **▶ Process with Hisaab-AI**.
- Or click **▶ Process inbox** (top right) to run all new messages one after another.
- **↻ Re-run** processes a message again (use it for M-04, see below).

### What a processed case shows

- A coloured **decision banner**: green *Ready*, blue *Question*, orange *Held*.
- A numbered **timeline**:
  1. **Read.** The text it read and which model read it (Whisper for voice, LightOnOCR for photos).
  2. **Understand.** The intent with probability bars, and a table of every field pulled out and by which model. Values that are not in the original message are listed as *not trusted*.
  3. **Match to the books.** Which farmer, buyer, lot or crop, with reranker scores and the evidence.
  4. **Check the rules.** Plain-Python checks (pass / fail) and the live prices used.
  5. **Payout slip (patti).** Shown as a receipt: deductions line by line, and the net amount.
  6. **Reply.** The draft in the farmer's language, its English meaning, the guard model's verdict, and every translation attempt (including the ones rejected, and why).
- At the bottom: **SIE model calls** (each call, its time, whether it was cached) and the **structured JSON**.

You can link straight to a case: `/app#M-04`.

### The seven demo messages

M-02, M-04 and M-07 are real recordings and a real photo. Press play on a voice note to hear it.

| # | From | What it is | Expected result | What to look at |
|---|---|---|---|---|
| **M-01** | unknown number | Hinglish text: *"Sanju bhau Junnar wala… paisa kab milega?"* | ✅ **Ready**: pay Sanjay Kale **₹72,845** | Farmer found from a nickname plus village on a new number. Patti: ₹89,090 − 6% commission − labour − weighing − ₹10,000 advance. The reply is in Hindi. |
| **M-02** | Ramesh Patil | 🎤 real Marathi voice note. Whisper hears roughly: *"मी रमेश पाठील बोलतोई, शीरु रहुन, माजा कांदा परवा आला होता, त्याचे पशे कदी मिडनार?"* | ✅ **Ready**: a reply only | Two Ramesh Patils live in Shirur and both are listed. He says *कांदा* (onion) and only one has onion in the yard, so the agent picks him and shows why. His lot is not sold yet, so the Marathi reply gives today's onion price. Click **This farmer** on the other candidate to override: the case is redone for that farmer. |
| **M-03** | Weighbridge | 📷 photo of a printed weighbridge slip | ✅ **Ready**: record the net weight on LOT-0412 | OCR reads the slip. The agent checks gross − tare = net and the kg per bag, and finds the lot from the vehicle number. |
| **M-04** | Gupta Traders | 📷 real photo of a handwritten sale chit | Before M-03 is approved: ❓ **Question** ("LOT-0412 has no weighbridge weight yet"). After: ⛔ **Held** | **Approve M-03 first**, then click **↻ Re-run** on M-04. The rate ₹1,400 is about half today's median, and the sale would push Gupta Traders over their ₹2,00,000 credit limit. Both rules fail. There is no Approve button. |
| **M-05** | Bank | 📊 bank statement CSV | ✅ **Ready** (3 matched) | 3 credits are matched to buyers from the bank narration (e.g. "SAI AGRO"). One unknown payer is flagged, not guessed. |
| **M-06** | Lakshmi Jadhav | Marathi text asking the price | ✅ **Ready**: a reply only | The reply quotes live Agmarknet prices for her crop, in Marathi. |
| **M-07** | Irfan Shaikh | 🎤 real Hindi voice note: *"…इर्फान शेक राहूरी से आज 35 बोरी प्याज लेकर आ रहा हूँ, गाड़ी नंबर MH17AB2290…"* | ✅ **Ready**: register a new lot | Matched by name, village and phone together. Opens a new lot (35 bags of onion, vehicle MH17AB2290) and replies in Hindi. |

### New message (top right: **＋ New message**)

- **Typed text:** type `Ramesh Patil Shirur ka paisa kitna` and process it. Expected: ❓ **Question**: *which Ramesh Patil?* (no crop, no father's name, so it asks instead of guessing).
- **Voice note:** attach a `.ogg`, `.mp3`, `.wav` or `.m4a` file. You can use `data/inbox/voice_irfan_hindi.ogg`. Expected: a Hindi transcript, then an arrival case. A brand-new recording uses live models, so on a cold model it can take about a minute.
- **Photo / PDF / CSV:** attach a photo or PDF of a slip, or a bank CSV. (Try `data/inbox/weighbridge_slip_ws4471.png`.)
- **Live site:** the judge passcode is shown in this box and applied for you, so uploads and typed messages just work.

**Check**

- [ ] First visit: M-01 and M-03 process by themselves and the Approvals count in the sidebar shows **2**.
- [ ] **Process inbox** works through all seven. M-01, M-02, M-03, M-05, M-06, M-07 end **Ready**; M-04 ends **Question**.
- [ ] M-02 lists both Ramesh Patils and picks the one with onion; **This farmer** on the other redoes the case.
- [ ] Voice notes play (M-02, M-07).
- [ ] After approving M-03, **↻ Re-run** on M-04 gives **Held** with two failing rules and no approve button.
- [ ] A typed message with no crop asks which Ramesh.
- [ ] Filter chips change the list; the counts add up.

---

## 3. Approvals (`/approvals`)

- **KPI tiles:** cases waiting, total farmer payouts waiting, cases that need a person, cases decided today.
- **Ready to approve:** one card per case with the action, the amount and the exact reply that will be sent (with its English meaning).
  - **✓ Approve** updates the books and sends the reply.
  - **Reject** asks for a reason.
  - **Details** opens the full case.
- **Needs a person to look:** questions and held cases. These cannot be approved blindly.

**Check** (after processing the inbox)

- [ ] Approve M-01: the sidebar count drops by one.
- [ ] Approve M-03, then M-05 and M-07.
- [ ] Reject one case with a reason: it moves out of the queue.
- [ ] M-04 (held) shows under *Needs a person to look* with no Approve button.

---

## 4. Ledger (`/ledger`)

Three tabs:

- **Lots:** every lot with weight, buyer, rate, sale value and status (arrived → weighed → sold → paid).
- **Farmers:** includes the two Ramesh Patils (told apart by father's name) and each farmer's advance.
- **Buyers:** the **credit used** bars. Gupta Traders is already near the limit, which is why M-04 is held.

**Check**

- [ ] After approving M-01: LOT-0413 is *paid* and Sanjay Kale's advance goes from ₹10,000 to ₹0.
- [ ] After approving M-03: LOT-0412 has its net weight.
- [ ] After approving M-07: a new lot **LOT-0416** (35 bags of onion) appears under Lots.
- [ ] After approving M-05: buyer balances go down by the matched payments.
- [ ] All three tabs open and show rows.
- [ ] **＋ Add farmer** (e.g. Ganpat Lokhande, Otur), then **＋ Add lot** for him, then send the message `Ganpat Lokhande Otur se bol raha hu, aaj 30 bori pyaaz leke aa raha hu` in **＋ New message**: the agent finds him and answers.

---

## 5. Market prices (`/prices`)

- Pick a crop: Onion, Potato, Tomato, Garlic or Soyabean.
- **KPI tiles:** median price, typical range, number of markets, and the band outside which the agent **holds** a sale (below 75% or above 140% of the median).
- **Chart:** one row per market. The pale bar is lowest to highest price; the dot is the modal price; the dashed line is the median. Hover a row for numbers. Impossible prices (e.g. ₹10 per quintal) are faded and labelled as likely data-entry errors.
- **Table** shows the same numbers as rows.

**Check**

- [ ] Each of the five crops shows a chart (or a clear "no prices" note).
- [ ] Hover shows a tooltip.
- [ ] Table view lists rows.

---

## 6. Activity (`/activity`)

- **Sent on WhatsApp:** every reply that actually went out, in the farmer's language. Replies appear only after approval.
- **Audit log:** every event, newest first (received, processed, farmer chosen by a person, approved, rejected). Click a case ID to open it.

**Check**

- [ ] After approving or rejecting, both lists have new entries.
- [ ] A case ID opens that case in the Workspace.

---

## 7. Sidebar tools

- **⚡ Warm up models:** wakes the SIE models so cases finish in seconds. It needs the passcode on the live site.
- **↺ Reset demo data:** back to seven new messages. After a reset, the next visit to the Workspace plays the first-visit run again.

**Check**

- [ ] Reset returns the inbox to seven *New* messages and an empty Approvals queue.

---

## 8. A 3-minute demo script

1. **Landing page** (20 s): the hero, then scroll to *Safety*.
2. **Workspace**: it processes M-01 by itself. Open M-01 (40 s): nickname matched, patti worked out, reply in Hindi.
3. **M-02** (30 s): play the real Marathi voice note. Two Ramesh Patils; the crop tells them apart.
4. **M-03, then Approvals** (30 s): the weighbridge slip is read and checked. Approve M-01 and M-03.
5. **M-04** (30 s): re-run it. A real handwritten chit, a price about half the market, a buyer over the limit: held.
6. **Ledger** (20 s): LOT-0413 is paid, Sanjay's advance is recovered, LOT-0412 has its weight.
7. **Prices** (20 s): the live government data behind the price check.

---

## 9. If something looks wrong

| Symptom | Fix |
|---|---|
| Live site loads slowly the first time | It was asleep. Wait about a minute; it is fast afterwards |
| A new upload takes more than a minute | A model was cold. Click **⚡ Warm up models**, then **↻ Re-run** |
| The price ticker says "unavailable" | data.gov.in is slow or down. The agent falls back to `data/price_snapshot.json` |
| Upload says "needs the demo passcode" (live site) | Enter the passcode. The seven demo messages never need it |
| Something got approved by mistake | **↺ Reset demo data** |
| Port 8000 is busy (local) | Stop the other server, or change the port with the `PORT` environment variable |

---

## 10. Automatic checks

```bash
python scripts/selfcheck.py        # 31 checks on the seven demo messages, in memory, no side effects
python scripts/eval_matching.py --seed 21   # farmer matching on a fresh 50-farmer set: 0% wrong
```

Last run (Dec 5): selfcheck **31/31**; matching **100% right, 0% asked, 0% wrong** on seed 21, **98% right, 2% asked, 0% wrong** on seed 7. A browser run that clicks through every page above (65 checks, including phone width) passed locally with no JavaScript errors; on the live site every page, all seven messages and the passcode refusal were checked.
