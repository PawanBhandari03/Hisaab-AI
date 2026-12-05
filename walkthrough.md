# Walkthrough: how to try Hisaab AI

This is a guided tour of the website. It takes about 10 minutes. You can follow it to check the project or to record the demo video.

Words used below:

- **mandi**: a wholesale crop market.
- **arhtiya**: the commission agent who sells a farmer's crop.
- **patti**: the farmer's payout slip.
- **quintal**: 100 kg.

---

## 1. Start the app

You need Python 3.12 and the keys in `.env` (copy `.env.example` and fill in `SIE_API_KEY` and `DATA_GOV_IN_KEY`; `GEMINI_API_KEY` is optional).

```bash
uv venv --python 3.12 .venv          # once
.venv\Scripts\activate               # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt      # once
python -m hisaab.app
```

Open **http://localhost:8000**.

> **Before a live demo:** open any app page and click **⚡ Warm up models** at the bottom of the sidebar. An SIE model that has been idle can take up to a minute to start. Warming up first makes every case finish in seconds.
>
> **To start over at any time:** click **↺ Reset demo data** in the sidebar. The ledger, inbox and cases go back to the starting state.

---

## 2. The pages

| Page | URL | What it is for |
|---|---|---|
| Landing | `/` | What the product is, how it works, live prices, the models used, glossary |
| Workspace | `/app` | The inbox. Every message becomes a *case* that you can open step by step |
| Approvals | `/approvals` | Everything waiting for a person's OK. Approve or reject in one click |
| Ledger | `/ledger` | The books: lots, farmers (advances), buyers (credit used) |
| Market prices | `/prices` | Today's Agmarknet prices per market, which the agent uses to hold bad sales |
| Activity | `/activity` | Replies actually sent, and an audit log of who did what |

The green strip under every page title is a **live price ticker**. It shows today's median price for five crops, fetched from data.gov.in.

---

## 3. Landing page (`/`)

Scroll from top to bottom:

1. **Hero:** a WhatsApp chat where a Marathi farmer asks about money. The agent asks which Ramesh Patil he is, because two farmers share that name. The payout slip card shows how a payout is worked out.
2. **The problem:** three cards: messy multilingual input, same-name farmers, money that must be exact.
3. **How it works:** the six steps (Read → Understand → Match → Check → Settle → Reply), each tagged with the SIE model it uses.
4. **Safety:** a real kind of translation failure we saw in testing. One model turned *onion* into *garlic*, and another left the word in English. The agent rejects both and uses a reviewed template instead.
5. **Live data:** today's prices from Agmarknet. Click a card to open that crop on the Prices page.
6. **Models, comparison, glossary**, then **Open the agent desk →**.

---

## 4. Workspace (`/app`): the main demo

On the left is the **inbox**, with filter chips (All, New, Ready, Questions, Held, Approved). On the right is the open **case**.

Click a message, then **▶ Process with Hisaab AI**. To run all of them one after another, use **▶ Process inbox** at the top right.

Each processed case shows:

- a coloured **decision banner** at the top: green *Ready*, blue *Question*, orange *Held*;
- a numbered **timeline** of what the agent did:
  1. **Read the message.** The text it read, and which model read it (Whisper for voice, LightOnOCR for photos).
  2. **Understand it.** The intent with probability bars, plus a table of every field pulled out and which model pulled it. Values the agent could not find in the original message are listed as *not trusted*.
  3. **Match to the books.** Which farmer, buyer, lot or crop this is, with reranker scores and the evidence for each.
  4. **Check the rules.** Plain-Python checks (✅ / ⛔) and the live market prices used.
  5. **Payout slip (patti).** Line-by-line deductions and the net amount, when money is involved.
  6. **Reply.** The draft in the farmer's language, its English meaning, the guard model's verdict, and *every translation attempt*, including the ones the agent rejected and why.
- At the bottom: **SIE model calls** (every call, its time, and whether it was cached) and the **structured JSON output**.

### The seven demo messages, and what to look for

M-02, M-04 and M-07 are real: two WhatsApp voice notes and a photo of a handwritten chit, recorded by hand. Press ▶ on a voice note to hear it.

| # | From | What it is | Expected result | What to point out |
|---|---|---|---|---|
| **M-01** | unknown number | Hinglish text: *"Sanju bhau Junnar wala… paisa kab milega?"* | ✅ **Ready**: pay Sanjay Kale **₹72,845** | The farmer is found from a nickname plus village, with a new phone number. The patti is ₹89,090 − 6% commission − labour − weighing − ₹10,000 advance. The reply is in Hindi, and the translation attempts show why the template was chosen. |
| **M-02** | Ramesh Patil | 🎤 real Marathi voice note. Whisper hears: *"मी रमेश पाठील बोलतोई, शीरु रहुन, माजा कांदा परवा आला होता, त्याचे पशे कदी मिडनार?"* | ✅ **Ready**: a reply only | Speech-to-text misspells the name and village (*पाठील*, *शीरु*); the agent still finds Shirur. There are **two** Ramesh Patils in Shirur, and both are shown, but he says *कांदा* (onion) and only one of them has onion in the yard, so it picks him and says why. His lot isn't sold yet, so the Marathi reply gives today's onion prices. If the message had no crop, the agent would **ask** instead (tested in `selfcheck.py`). Click **This farmer** on the other candidate to override. |
| **M-03** | Weighbridge | 📷 photo of a printed weighbridge slip | ✅ **Ready**: record the net weight on LOT-0412 | OCR reads the slip. The agent checks the slip's own arithmetic (gross − tare = net) and the kg per bag. It finds the lot from the vehicle number. |
| **M-04** | Gupta Traders | 📷 real photo of a handwritten sale chit | ⛔ **Held** (after M-03 is approved) | **Approve M-03 first.** Until the weight is in the books, the agent answers *"LOT-0412 has no weighbridge weight yet, so the sale can't be valued."* After that, click **↻ Re-run**. The rate ₹1,400 is about **half** today's median (≈ ₹2,940), and the sale would push Gupta Traders past their ₹2,00,000 credit limit. Both rules show ⛔. Nothing can be approved. |
| **M-05** | Bank | 📊 bank statement CSV | ✅ / ❓ | 3 credits are matched to buyers by their bank narration (e.g. "SAI AGRO"). One unknown payer is flagged, not guessed. |
| **M-06** | Lakshmi Jadhav | Marathi text asking about the price | ✅ **Ready**: a reply only | The reply quotes **live** Agmarknet prices for her crop in Marathi. |
| **M-07** | Irfan Shaikh | 🎤 real Hindi voice note: *"…इर्फान शेक राहूरी से आज 35 बोरी प्याज लेकर आ रहा हूँ, गाड़ी नंबर MH17AB2290…"* | ✅ **Ready**: register a new lot | Matched by name, village and phone together. The agent opens a new lot (35 bags of onion, vehicle MH17AB2290) and replies in Hindi. |

Also try **＋ New message** (top right). Type anything in Hindi, Marathi or English, or attach a voice note (`.ogg`, `.mp3`, `.wav`, `.m4a`), a photo, or a bank CSV, then process it.

You can link straight to a case: `http://localhost:8000/app#M-04`.

---

## 5. Approvals (`/approvals`)

- The **KPI tiles** show how many cases are waiting, the total farmer payouts waiting, how many cases need a person, and how many were decided today.
- **Ready to approve:** one card per case, with the action, the amount, and the exact reply that will be sent (with its English meaning).
  - **✓ Approve** updates the books and sends the reply.
  - **Reject** asks for a reason.
  - **Details** opens the full case.
- **Needs a person to look:** questions and held cases (for example M-04). These cannot be approved blindly.

**Try it:** approve M-01. The Approvals count in the sidebar drops by one.

---

## 6. Ledger (`/ledger`)

Three tabs:

- **Lots:** every lot in the yard, with its weight, buyer, rate, sale value and status (arrived → weighed → sold → paid).
- **Farmers:** includes the **two Ramesh Patils**, told apart only by their father's name, and each farmer's outstanding advance.
- **Buyers:** the **credit used** bars. Gupta Traders is already at 93% of their limit, which is why M-04 is held.

**Try it:** after approving M-01, LOT-0413 changes to *paid*, and Sanjay Kale's advance drops from ₹10,000 to ₹0. After approving M-03, LOT-0412 gets its net weight.

---

## 7. Market prices (`/prices`)

- Pick a crop: Onion, Potato, Tomato, Garlic or Soyabean.
- The **KPI tiles** show the median price, the typical range, the number of markets reporting, and the exact band outside which the agent **holds** a sale (below 75% or above 140% of the median).
- **Chart:** one row per market.
  - The pale bar runs from the lowest to the highest price.
  - The dot is the modal price, the price most trades happened at.
  - The dashed orange line is the median across markets.
  - Hover a row for its numbers.
  - Rows with impossible prices (e.g. ₹10 per quintal) are faded and labelled as likely data-entry errors. Government data has these, and the agent's range ignores them.
- Switch to **Table** for the same numbers as a table.

---

## 8. Activity (`/activity`)

- **Sent on WhatsApp:** every reply that actually went out, in the farmer's language. Replies appear here only after approval.
- **Audit log:** every event, newest first: message received, processed, farmer chosen by a person, approved or rejected. Click a case ID to open it.

---

## 9. A 3-minute demo script

1. **Landing page** (20 s): the hero, then scroll to *Safety*.
2. **Workspace → M-01** (40 s): a Hinglish nickname is matched to the right farmer, the patti is worked out, and the reply is in Hindi.
3. **M-02** (30 s): play the real Marathi voice note. There are two Ramesh Patils; the crop he names tells them apart, and the agent shows both with its reason.
4. **M-03, then Approvals** (30 s): the weighbridge slip is read and checked. Approve M-01 and M-03.
5. **M-04** (30 s): a real handwritten chit, a price 52% below the market and a buyer over their credit limit, so the case is held.
6. **Ledger** (20 s): LOT-0413 is paid, Sanjay's advance is recovered, and LOT-0412 has its weight.
7. **Prices** (20 s): the live government data behind the price check.

---

## 10. If something looks wrong

| Symptom | Fix |
|---|---|
| A case takes more than a minute | A model was cold. Click **⚡ Warm up models**, then **↻ Re-run** |
| The price ticker says "unavailable" | data.gov.in is slow or down. The agent falls back to `data/price_snapshot.json` automatically |
| Something got approved by mistake | **↺ Reset demo data** in the sidebar |
| Port 8000 is busy | Stop the other server, or change the port at the bottom of `hisaab/app.py` |
