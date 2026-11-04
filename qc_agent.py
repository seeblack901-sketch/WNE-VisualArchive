from pathlib import Path
from PIL import Image, ImageEnhance

class QCAGent:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.dv = self.data_dir / "display_variants"
        self.dv.mkdir(parents=True, exist_ok=True)
    def create_display_variant(self, path, style="readable"):
        try:
            img = Image.open(path)
            if style == "readable":
                img = ImageEnhance.Brightness(img).enhance(0.7)
            elif style == "darkened":
                img = ImageEnhance.Brightness(img).enhance(0.6)
            out = self.dv / (Path(path).stem + "_var_" + style + ".jpg")
            img.save(out, quality=85)
            return str(out)
        except Exception:
            return None
