import os
from PIL import Image

OUT_DIR = "assets/spells"
os.makedirs(OUT_DIR, exist_ok=True)

LIB_IMG = "Capture d'écran 2026-11-27 143321.png"
CARDS_IMG = "Capture d'écran 2026-11-27 143351.jpg"


def slice_library(img_path: str) -> None:
    if not os.path.isfile(img_path):
        print(f"Introuvable : {img_path}")
        return

    img = Image.open(img_path)
    w, h = img.size

    # Grille 5 colonnes x 3 lignes dans la bibliothèque
    left, right = int(w * 0.04), int(w * 0.97)
    top, bottom = int(h * 0.29), int(h * 0.94)

    cols, rows = 5, 3
    cell_w = (right - left) / cols
    cell_h = (bottom - top) / rows

    idx = 1
    for r in range(rows):
        for c in range(cols):
            x1 = int(left + c * cell_w + cell_w * 0.11)
            y1 = int(top + r * cell_h + cell_h * 0.11)
            x2 = int(left + (c + 1) * cell_w - cell_w * 0.11)
            y2 = int(top + (r + 1) * cell_h - cell_h * 0.11)
            img.crop((x1, y1, x2, y2)).save(os.path.join(OUT_DIR, f"slot_{idx:02d}.png"))
            idx += 1

    print(f"Bibliothèque : {idx - 1} icônes enregistrées dans {OUT_DIR}")


def slice_cards(img_path: str) -> None:
    if not os.path.isfile(img_path):
        print(f"Introuvable : {img_path}")
        return

    img = Image.open(img_path)
    w, h = img.size

    # Coordonnées approximatives des 4 icônes (x1, y1, x2, y2) en ratios
    boxes = {
        "etendard.png": (0.045, 0.105, 0.115, 0.195),
        "uppercut.png": (0.370, 0.115, 0.435, 0.205),
        "bond.png": (0.045, 0.605, 0.115, 0.695),
        "eventrail.png": (0.370, 0.605, 0.435, 0.695),
    }

    saved = 0
    for filename, (x1r, y1r, x2r, y2r) in boxes.items():
        crop = img.crop((int(w * x1r), int(h * y1r), int(w * x2r), int(h * y2r)))
        crop.save(os.path.join(OUT_DIR, filename))
        saved += 1

    print(f"Fiches : {saved} icônes enregistrées dans {OUT_DIR}")


if __name__ == "__main__":
    slice_library(LIB_IMG)
    slice_cards(CARDS_IMG)