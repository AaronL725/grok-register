"""Compare fixture screenshots with reviewed reference captures at identical sizes.

The references are low-resolution visual review images, not a pixel-perfect UI specification.
"""
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageStat

NAMES = ["light-1280-overview","light-1280-settings","light-1280-accounts","light-390-overview","dark-1280-overview","dark-390-history","login-390"]
MAX_AVERAGE_DIFFERENCE = 0.09

def main() -> None:
    screenshots = Path(sys.argv[1])
    baseline = Path(__file__).with_name("visual-baselines")
    errors = []
    for name in NAMES:
        with Image.open(baseline / f"{name}.jpg") as reference, Image.open(screenshots / f"{name}.jpg") as current:
            expected = reference.convert("RGB")
            actual = current.convert("RGB").resize(expected.size, Image.Resampling.LANCZOS)
            difference = ImageStat.Stat(ImageChops.difference(expected, actual)).mean
            score = sum(difference) / (3 * 255)
            print(f"{name}: normalized mean pixel difference {score:.3f}")
            if score > MAX_AVERAGE_DIFFERENCE:
                errors.append(name)
    if errors:
        raise SystemExit("Visual review required: " + ", ".join(errors))

if __name__ == "__main__":
    main()
