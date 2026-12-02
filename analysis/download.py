"""Download and verify the November 12, 2026 release (732 MB)."""
import hashlib
import shutil
from pathlib import Path
from urllib.request import Request, urlopen

URL = ("https://api.kaggle.com/v1/datasets/download/kaggle/"
       "the-pokemon-company-ptcg-ai-battle-challenge-playground-episodes-2026-11-12"
       "?datasetVersionNumber=1")
SHA256 = "1f1e1f38cfd35f004a723f41db55b6d4840764f56bf9c93007b0c66dc68ec090"
DEST = Path(__file__).resolve().parents[1] / "work" / "episodes.zip"


def verified(path):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == SHA256


if __name__ == "__main__":
    DEST.parent.mkdir(exist_ok=True)
    if not verified(DEST):
        part = DEST.with_suffix(".part")
        with urlopen(Request(URL, headers={"User-Agent": "ptcg-comeback-analysis"}), timeout=120) as src, part.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        if not verified(part):
            raise RuntimeError("The archive checksum differs from the studied release.")
        part.replace(DEST)
    print(DEST)
