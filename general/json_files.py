"""Reading and writing JSON files, the way all the system's state is kept."""
import json
import os
import uuid


def read(path, default):
    """The file's JSON, or `default` if the file doesn't exist yet."""
    if not path.exists():
        return default
    return json.loads(path.read_text())


def write(path, value):
    """Write through a temporary file, so a half-written file is never read."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{uuid.uuid4().hex[:6]}.tmp")
    tmp.write_text(json.dumps(value, indent=2))
    os.replace(tmp, path)
