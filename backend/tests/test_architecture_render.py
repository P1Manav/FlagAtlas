import struct
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT_DIR = Path(__file__).resolve().parent.parent.parent


def get_png_dimensions(png_path: Path) -> tuple[int, int]:
    """Extract width and height from PNG IHDR chunk without requiring Pillow."""
    if Image is not None:
        with Image.open(png_path) as img:
            return img.size
    with open(png_path, "rb") as f:
        data = f.read(24)
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            return struct.unpack(">II", data[16:24])
    raise ValueError(f"Not a valid PNG file: {png_path}")


def test_architecture_diagram_assets():
    png_path = ROOT_DIR / "docs" / "architecture.png"
    svg_path = ROOT_DIR / "docs" / "architecture.svg"
    mmd_path = ROOT_DIR / "docs" / "architecture.mmd"

    assert mmd_path.exists(), "docs/architecture.mmd must exist"
    assert svg_path.exists(), "docs/architecture.svg must exist"
    assert png_path.exists(), "docs/architecture.png must exist"

    width, height = get_png_dimensions(png_path)
    assert width >= 2000, f"Architecture PNG width {width} must be >= 2000px"
    assert height >= 1000, f"Architecture PNG height {height} must be >= 1000px"


def test_native_mermaid_diagram_files():
    diagram_files = [
        "incident_to_fix.mmd",
        "action_service_states.mmd",
        "ledger_hash_chain.mmd",
        "self_flags_flow.mmd",
    ]
    for filename in diagram_files:
        path = ROOT_DIR / "docs" / "diagrams" / filename
        assert path.exists(), f"Diagram file docs/diagrams/{filename} must exist"
        content = path.read_text(encoding="utf-8").strip()
        assert len(content) > 50, f"Diagram file {filename} must not be empty"
