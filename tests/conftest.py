import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
def attesi():
    return json.loads((ROOT / "tests" / "attesi.json").read_text(encoding="utf-8"))
