import argparse
import json
import math
import os
import sys
import types

import torch
from PIL import Image

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model")
sys.path.insert(0, MODEL_DIR)

# Lightweight torchvision-free NormalizePAD matching UTRNet's utils.py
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

from model import Model  # noqa: E402
from utils import CTCLabelConverter, NormalizePAD  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lines-dir", required=True)
    args = parser.parse_args()

    with open(os.path.join(MODEL_DIR, "UrduGlyphs.txt"), "r", encoding="utf-8") as f:
        glyphs = "".join(line.strip("\n") for line in f.readlines()) + " "

    device = torch.device("cpu")
    converter = CTCLabelConverter(glyphs)
    model = Model(num_class=len(converter.character), device=device).to(device)
    ckpt_path = os.path.join(MODEL_DIR, "best_norm_ED.pth")
    model.load_state_dict(torch.load(ckpt_path, map_location=device, weights_only=True))
    model.eval()

    line_files = sorted(
        f for f in os.listdir(args.lines_dir) if f.lower().endswith(".png")
    )
    results = []
    probs_all = []
    transform = NormalizePAD((1, 32, 400))

    for fname in line_files:
        img = Image.open(os.path.join(args.lines_dir, fname)).convert("L")
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        w, h = img.size
        ratio = w / float(h) if h > 0 else 1.0
        resized_w = 400 if math.ceil(32 * ratio) > 400 else max(1, math.ceil(32 * ratio))
        img = img.resize((resized_w, 32), Image.Resampling.BICUBIC)
        tensor = transform(img).unsqueeze(0).to(device)
        with torch.no_grad():
            preds = model(tensor)
            probs = torch.softmax(preds, dim=2)
            max_probs, preds_index = probs.max(2)
            preds_size = torch.IntTensor([preds.size(1)])
            text = converter.decode(preds_index.data, preds_size.data)[0]
            # Mean probability over non-blank CTC steps
            non_blank = preds_index[0] != 0
            if non_blank.any():
                line_prob = float(max_probs[0][non_blank].mean().item())
            else:
                line_prob = 0.0
            probs_all.append(line_prob)
            results.append({"file": fname, "text": text, "prob": round(line_prob, 3)})

    mean_prob = round(sum(probs_all) / len(probs_all), 3) if probs_all else 0.0
    print(json.dumps({"lines": results, "mean_prob": mean_prob}, ensure_ascii=False))


if __name__ == "__main__":
    main()
