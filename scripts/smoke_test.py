"""Check which SIE capabilities work for Hisaab-AI's inputs. Usage: python scripts/smoke_test.py [samples_dir]"""

from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageOps
from sie_sdk import SIEClient
from sie_sdk.types import Item

WAIT_S = 900
ROOT = Path(__file__).resolve().parent.parent


def client() -> SIEClient:
    load_dotenv(ROOT / ".env")
    return SIEClient(api_key=os.environ["SIE_API_KEY"], base_url="https://api.superlinked.com", timeout_s=WAIT_S)


def plain(value):
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def run(name, work):
    start = time.time()
    try:
        out = work()
        print(f"\n=== {name} OK ({time.time() - start:.1f}s)\n{json.dumps(plain(out), ensure_ascii=False, indent=1)[:1500]}")
    except Exception as error:  # report every failure and keep testing the rest
        print(f"\n=== {name} FAILED ({time.time() - start:.1f}s): {type(error).__name__}: {str(error)[:400]}")


SCHEMA = {
    "type": "object",
    "properties": {
        "farmer_name": {"type": "string", "description": "name of the farmer or seller"},
        "village": {"type": "string", "description": "village or place the farmer is from"},
        "commodity": {"type": "string", "description": "crop or produce, e.g. onion, pyaaz, kanda"},
        "bags": {"type": "string", "description": "number of bags (bori, gunny, katta)"},
        "weight": {"type": "string", "description": "weight in quintal or kg"},
        "rate": {"type": "string", "description": "price per quintal in rupees"},
    },
}

TEXTS = {
    "hinglish": "Namaste seth, main Ramesh Patil Shirur se. Kal 40 bori pyaaz bheja tha, rate 1850 laga kya?",
    "marathi": "नमस्कार शेठ, मी रमेश पाटील, शिरूरहून. काल ४० गोणी कांदा पाठवला, भाव १८५० मिळाला का?",
    "hindi": "नमस्ते सेठ जी, मैं रमेश पाटिल शिरूर से। कल 40 बोरी प्याज़ भेजा था, भाव 1850 लगा क्या?",
}

LEDGER = [
    "F-101 Ramesh Bhausaheb Patil, Shirur, Pune",
    "F-102 Ramesh Kale, Junnar, Pune",
    "F-103 Suresh Patil, Shirur, Pune",
    "F-104 Rameshwar Pawar, Ahmednagar",
]


def main() -> None:
    c = client()
    for key, text in TEXTS.items():
        run(f"extract gliner2-large [{key}]", lambda t=text: c.extract(
            "fastino/gliner2-large-v1", Item(text=t), output_schema=SCHEMA, provision_timeout_s=WAIT_S))

    run("rerank ledger match [Ramesh Patil Shirur]", lambda: c.score(
        "Qwen/Qwen3-Reranker-4B", Item(text="रमेश पाटील, शिरूर"), [Item(text=x) for x in LEDGER],
        instruction="Which ledger entry is the same farmer?", provision_timeout_s=WAIT_S))

    reply_en = "Ramesh ji, your 40 bags of onion sold at Rs 1850 per quintal. Payout Rs 61,420 is waiting for approval."
    for tag, lang in (("<2mr>", "marathi"), ("<2hi>", "hindi")):
        run(f"translate madlad -> {lang}", lambda t=tag: c.generate(
            "google/madlad400-3b-mt", f"{t} {reply_en}", max_new_tokens=200, provision_timeout_s=WAIT_S))
    run("translate Hy-MT2 -> marathi", lambda: c.chat_completions(
        "tencent/Hy-MT2-1.8B",
        [{"role": "user", "content": f"Translate the following text into Marathi. Output only the translation.\n\n{reply_en}"}],
        max_completion_tokens=300, temperature=0.0, provision_timeout_s=WAIT_S))

    run("guard Qwen3Guard", lambda: c.chat_completions(
        "Qwen/Qwen3Guard-Gen-4B", [{"role": "user", "content": reply_en}],
        max_completion_tokens=64, temperature=0.0, provision_timeout_s=WAIT_S)["choices"][0]["message"]["content"])

    samples = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "samples"
    for path in sorted(samples.glob("*")) if samples.exists() else []:
        suffix = path.suffix.lower().lstrip(".")
        if suffix in ("wav", "mp3", "ogg", "opus", "m4a", "flac"):
            audio = {"data": path.read_bytes(), "format": suffix}
            for lang in ("hi", "mr", None):
                opts = {"language": lang} if lang else {}
                run(f"whisper [{path.name}] lang={lang}", lambda a=audio, o=opts: c.extract(
                    "openai/whisper-large-v3-turbo", Item(audio=a), options=o, provision_timeout_s=WAIT_S))
        elif suffix in ("jpg", "jpeg", "png", "webp"):
            image = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            image.thumbnail((2048, 2048))
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            png = buffer.getvalue()
            run(f"ocr LightOnOCR-3 [{path.name}]", lambda p=png: c.extract(
                "lightonai/LightOnOCR-3-4B", Item(images=[p]), provision_timeout_s=WAIT_S))


if __name__ == "__main__":
    main()
