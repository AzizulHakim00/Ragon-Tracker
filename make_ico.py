import base64
import re
from pathlib import Path
from PIL import Image

base_dir = Path(__file__).resolve().parent
icons_dir = base_dir / "assets" / "icons"
svg_path = icons_dir / "rajon_tracker.svg"
png_path = icons_dir / "rajon_tracker.png"
ico_path = icons_dir / "rajon_tracker.ico"

if not svg_path.exists():
    raise SystemExit(f"Error: Could not find {svg_path}")

svg_text = svg_path.read_text(encoding="utf-8")
match = re.search(r'href=\"data:image/png;base64,([^\"]+)\"', svg_text)
if not match:
    raise SystemExit("Error: Embedded PNG not found in SVG")

png_path.write_bytes(base64.b64decode(match.group(1)))

with Image.open(png_path) as image:
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    size = max(image.size)
    square = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    x_offset = (size - image.width) // 2
    y_offset = (size - image.height) // 2
    square.paste(image, (x_offset, y_offset), image)
    square.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])

print(f"Successfully generated {png_path} and {ico_path}")
