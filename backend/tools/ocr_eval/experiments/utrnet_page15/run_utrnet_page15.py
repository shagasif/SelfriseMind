import ctypes
import ctypes.wintypes
import html
import importlib.metadata
import json
import math
import os
import subprocess
import sys
import time

import torch
from PIL import Image, ImageOps

EXP_DIR = r"d:\Vibe-Coding\SelfriseMind\backend\tools\ocr_eval\experiments\utrnet_page15"
MODEL_DIR = os.path.join(EXP_DIR, "model")
LINES_DIR = os.path.join(EXP_DIR, "lines")
PAGE_IMG = os.path.join(EXP_DIR, "page_15_300dpi.png")
BASELINE_TXT = r"d:\Vibe-Coding\SelfriseMind\backend\tools\ocr_eval\experiments\300dpi_psm3\page_15.txt"
TESSERACT_EXE = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TESSDATA_DIR = r"d:\Vibe-Coding\SelfriseMind\backend\tessdata"

sys.path.insert(0, MODEL_DIR)

# Provide lightweight torchvision-free NormalizePAD matching UTRNet's utils.py
import types
fake_tv = types.ModuleType("torchvision")
fake_tv_t = types.ModuleType("torchvision.transforms")
class _ToTensor:
    def __call__(self, img: Image.Image) -> torch.Tensor:
        w, h = img.size
        t = torch.tensor(list(img.getdata()), dtype=torch.float32).view(1, h, w)
        return t / 255.0
fake_tv_t.ToTensor = _ToTensor
fake_tv.transforms = fake_tv_t
sys.modules["torchvision"] = fake_tv
sys.modules["torchvision.transforms"] = fake_tv_t

from model import Model
from utils import CTCLabelConverter, NormalizePAD


def get_peak_rss_mb() -> float:
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).PeakWorkingSet64"],
        text=True,
    ).strip()
    return round(int(out) / (1024 * 1024), 2)


def recognize_line(img_pil: Image.Image, model: Model, converter: CTCLabelConverter, device: torch.device) -> str:
    img = img_pil.convert("L")
    img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    w, h = img.size
    ratio = w / float(h)
    resized_w = 400 if math.ceil(32 * ratio) > 400 else math.ceil(32 * ratio)
    img = img.resize((resized_w, 32), Image.Resampling.BICUBIC)
    transform = NormalizePAD((1, 32, 400))
    tensor = transform(img).unsqueeze(0).to(device)
    with torch.no_grad():
        preds = model(tensor)
        preds_size = torch.IntTensor([preds.size(1)])
        _, preds_index = preds.max(2)
        return converter.decode(preds_index.data, preds_size.data)[0]


def ocr_arabic_heading() -> str:
    im = Image.open(PAGE_IMG)
    # Crop Arabic heading region (below top decorative bar, above Urdu line 1)
    heading_crop = im.crop((140, 230, 2000, 565))
    heading_path = os.path.join(EXP_DIR, "arabic_heading_crop.png")
    heading_crop.save(heading_path)

    gray = ImageOps.autocontrast(ImageOps.grayscale(heading_crop), cutoff=1)
    import io
    buf = io.BytesIO()
    gray.save(buf, format="PNG")
    proc = subprocess.run(
        [TESSERACT_EXE, "stdin", "stdout", "--tessdata-dir", TESSDATA_DIR, "-l", "ara", "--psm", "6"],
        input=buf.getvalue(),
        capture_output=True,
        timeout=30,
        check=True,
    )
    return proc.stdout.decode("utf-8", errors="replace").strip()


def main() -> None:
    t_load0 = time.perf_counter()
    with open(os.path.join(MODEL_DIR, "UrduGlyphs.txt"), "r", encoding="utf-8") as f:
        glyphs = "".join(line.strip("\n") for line in f.readlines()) + " "

    device = torch.device("cpu")
    converter = CTCLabelConverter(glyphs)
    model = Model(num_class=len(converter.character), device=device).to(device)
    ckpt_path = os.path.join(MODEL_DIR, "best_norm_ED.pth")
    state = torch.load(ckpt_path, map_location=device, weights_only=True)
    model.load_state_dict(state)
    model.eval()
    load_sec = round(time.perf_counter() - t_load0, 3)

    with open(os.path.join(LINES_DIR, "line_coords.json"), "r", encoding="utf-8") as f:
        coords = json.load(f)

    line_results = []
    t_inf0 = time.perf_counter()
    for item in coords:
        lp = os.path.join(EXP_DIR, item["file"])
        img = Image.open(lp)
        t0 = time.perf_counter()
        txt = recognize_line(img, model, converter, device)
        dt = round(time.perf_counter() - t0, 3)
        line_results.append({**item, "sec": dt, "text": txt})
        print(f"LINE {item['line']:02d} ({dt:.3f}s): {txt}")
    inf_sec = round(time.perf_counter() - t_inf0, 3)
    peak_rss_mb = get_peak_rss_mb()

    utrnet_raw = "\n".join(r["text"] for r in line_results)
    with open(os.path.join(EXP_DIR, "utrnet_raw.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(utrnet_raw)

    arabic_heading = ocr_arabic_heading()
    with open(os.path.join(EXP_DIR, "arabic_heading_tesseract.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(arabic_heading)

    baseline_text = open(BASELINE_TXT, "r", encoding="utf-8").read()
    with open(os.path.join(EXP_DIR, "tesseract_baseline.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(baseline_text)

    combined = f"{arabic_heading}\n\n{utrnet_raw}"
    with open(os.path.join(EXP_DIR, "combined_output.txt"), "w", encoding="utf-8", newline="") as f:
        f.write(combined)

    pkgs = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    meta = {
        "model": "abdur75648/UTRNet-Large (best_norm_ED.pth)",
        "source_space": "https://huggingface.co/spaces/abdur75648/UrduOCR-UTRNet",
        "source_repo": "https://github.com/abdur75648/UTRNet-High-Resolution-Urdu-Text-Recognition",
        "license": "CC BY-NC 4.0",
        "checkpoint_bytes": os.path.getsize(ckpt_path),
        "python_version": sys.version,
        "packages": pkgs,
        "model_load_sec": load_sec,
        "total_inference_sec": inf_sec,
        "peak_rss_mb": peak_rss_mb,
        "lines": line_results,
    }
    with open(os.path.join(EXP_DIR, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # Build side-by-side HTML comparison
    line_rows = []
    for r in line_results:
        line_rows.append(
            f"<tr><td>Line {r['line']}</td>"
            f"<td><img src=\"{r['file']}\" style=\"max-width:100%;height:auto;border:1px solid #ddd;\"/></td>"
            f"<td dir=\"rtl\" style=\"font-family:'Amiri','Noto Naskh Arabic','Jameel Noori Nastaleeq',Tahoma,sans-serif;font-size:1.2rem;line-height:2;white-space:pre-wrap;\">{html.escape(r['text'])}</td>"
            f"<td>{r['sec']}s</td></tr>"
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>UTRNet-Large Controlled Experiment — Page 15</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 24px; background: #f6f3f0; color: #222; }}
    .card {{ background: #fff; border: 1px solid #d8c8c0; border-radius: 10px; padding: 18px; margin-bottom: 20px; }}
    .grid3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; }}
    pre {{ white-space: pre-wrap; unicode-bidi: plaintext; text-align: right; font-family: 'Amiri','Noto Naskh Arabic',Tahoma,sans-serif; font-size: 1.1rem; line-height: 2; background: #fafafa; padding: 12px; border: 1px solid #e5e5e5; border-radius: 6px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border: 1px solid #e0d6d0; padding: 8px; vertical-align: middle; }}
    th {{ background: #f3ece8; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>SelfriseMind — UTRNet-Large Page 15 Comparison</h1>
    <p><strong>Model:</strong> UTRNet-Large (<code>best_norm_ED.pth</code>, {meta['checkpoint_bytes']} bytes, CC BY-NC 4.0) · <strong>Load:</strong> {load_sec}s · <strong>Inference (9 lines):</strong> {inf_sec}s · <strong>Peak RSS:</strong> {peak_rss_mb} MB · <strong>Quantitative CER:</strong> NOT EVALUATED (no gold file)</p>
  </div>
  <div class="card grid3">
    <div><h3>Original Page 15 (300 DPI)</h3><img src="page_15_300dpi.png" style="width:100%;height:auto;border:1px solid #ddd;"/></div>
    <div><h3>Tesseract Baseline (urd+ara, 300 DPI, PSM 3, conf 0.583)</h3><pre dir="rtl">{html.escape(baseline_text)}</pre></div>
    <div><h3>Combined (Tesseract ara heading + UTRNet-Large Urdu)</h3><pre dir="rtl">{html.escape(combined)}</pre></div>
  </div>
  <div class="card">
    <h2>Line-by-Line UTRNet-Large Output</h2>
    <table><thead><tr><th>Line</th><th>Cropped Image</th><th>UTRNet-Large Raw Output</th><th>Time</th></tr></thead><tbody>{''.join(line_rows)}</tbody></table>
  </div>
</body>
</html>"""
    with open(os.path.join(EXP_DIR, "comparison.html"), "w", encoding="utf-8") as f:
        f.write(html_doc)

    print(f"DONE: load={load_sec}s, inf={inf_sec}s, peak_rss={peak_rss_mb} MB")


if __name__ == "__main__":
    main()
