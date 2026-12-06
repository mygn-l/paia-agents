"""LibreOffice, in its Docker container (libreoffice, set up by the base), which sees the home folder at the same
path: convert a document, spreadsheet or slides to another format. A tool of the MCP server, so an agent without
a shell can use it too. Its own LibreOffice profile keeps it from waiting on the one open in the user's browser."""
import re
import subprocess
from pathlib import Path

from general import paths

TIMEOUT = 5 * 60  # seconds


def convert_document(args):
    file, folder = Path(args["file"]).expanduser().resolve(), Path(args["folder"]).expanduser().resolve()
    fmt = args["format"]
    if not re.fullmatch(r"[a-z0-9]+(:[\w ()-]+)?", fmt):
        raise ValueError(f"not a format: {fmt}")
    for path in (file, folder):
        if paths.HOME.resolve() not in path.parents:
            raise PermissionError(f"{path} isn't in the home folder, which is all LibreOffice sees")
    if not file.is_file():
        raise FileNotFoundError(file)
    folder.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["docker", "exec", "libreoffice", "soffice", "-env:UserInstallation=file:///tmp/lo-headless",
                        "--headless", "--convert-to", fmt, "--outdir", str(folder), str(file)],
                       capture_output=True, text=True, timeout=TIMEOUT)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[-500:])
    return r.stdout.strip() or f"converted into {folder}"


TOOLS = [{"name": "convert_document", "run": convert_document,
          "description": "Convert a document, spreadsheet or slides with LibreOffice (the user's own, in Docker), for example a .docx to pdf. "
                         "The file and the folder for the result must be in the home folder.",
          "inputSchema": {"type": "object", "required": ["file", "format", "folder"], "properties": {
              "file": {"type": "string", "description": "the file's full path"},
              "format": {"type": "string", "description": "what to convert it to, like pdf, docx, xlsx or png"},
              "folder": {"type": "string", "description": "the folder for the result"}}}}]
