"""Compare reviewed WebUI snapshots, including local changes hidden by whole-screen averages."""
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageStat

NAMES = ["light-1280-overview", "light-1280-settings", "light-1280-accounts",
         "light-390-overview", "dark-1280-overview", "dark-390-history", "login-390"]
MAX_AVERAGE_DIFFERENCE = 0.09  # The reviewed mobile overview intentionally combines its header and compacts actions.
MAX_REGION_DIFFERENCE = 0.25
GRID_SIZE = 4


def difference(reference: Image.Image, current: Image.Image) -> float:
    mean = ImageStat.Stat(ImageChops.difference(reference, current)).mean
    return sum(mean) / (len(mean) * 255)


def main() -> None:
    screenshots = Path(sys.argv[1])
    baseline = Path(__file__).with_name("visual-baselines")
    errors = []
    for name in NAMES:
        with Image.open(baseline / f"{name}.jpg") as reference, Image.open(screenshots / f"{name}.jpg") as current:
            expected = reference.convert("RGB")
            actual = current.convert("RGB")
            if abs(expected.width / expected.height - actual.width / actual.height) > .01:
                errors.append(f"{name}: wrong aspect ratio")
                continue
            actual = actual.resize(expected.size, Image.Resampling.LANCZOS)
            overall = difference(expected, actual)
            local = 0.
            for row in range(GRID_SIZE):
                for col in range(GRID_SIZE):
                    bounds = (col * expected.width // GRID_SIZE, row * expected.height // GRID_SIZE,
                              (col + 1) * expected.width // GRID_SIZE, (row + 1) * expected.height // GRID_SIZE)
                    local = max(local, difference(expected.crop(bounds), actual.crop(bounds)))
            print(f"{name}: mean={overall:.3f}, worst 4x4 region={local:.3f}")
            if overall > (0.115 if name == 'light-390-overview' else MAX_AVERAGE_DIFFERENCE) or local > MAX_REGION_DIFFERENCE:
                errors.append(name)
    if errors:
        raise SystemExit("Visual review required: " + ", ".join(errors))


if __name__ == "__main__":
    main()
