"""Only installed, reviewed local adapters run here. No GitHub credential."""
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parent / 'tools'
tool = sys.argv[1]
if tool not in json.loads((root.parent/'manifest.json').read_text()):
    raise ValueError('Unknown source')
sys.path.insert(0, str(root / tool / 'scripts'))
import vps_recovery
result = vps_recovery.collect()
Path(sys.argv[2]).write_text(json.dumps(result, allow_nan=False, separators=(',', ':')))
