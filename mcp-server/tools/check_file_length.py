"""Check that files are short: each one over MAX_LINES lines is reported. A tool of the MCP server; agents use it
after creating each file. It only counts lines: it never returns a file's content."""
from pathlib import Path

MAX_LINES = 100


def problems(path):
    """What is wrong with the file, as a list of messages (empty if it passes)."""
    lines = len(path.read_text().splitlines())
    return [f"{lines} lines, the most is {MAX_LINES}"] if lines > MAX_LINES else []


def check_file_length(args):
    found = []
    for name in args["files"]:
        path = Path(name).expanduser()
        try:
            found += [f"{path}: {message}" for message in problems(path)]
        except (OSError, UnicodeDecodeError) as e:
            found.append(f"{path}: {e}")
    return "\n".join(found) or "all short enough"


TOOLS = [{"name": "check_file_length", "run": check_file_length,
          "description": f"Check that files are at most {MAX_LINES} lines. Use it after creating each file. Returns each file "
                         "that's over, or that couldn't be read, or 'all short enough'.",
          "inputSchema": {"type": "object", "required": ["files"], "properties": {
              "files": {"type": "array", "items": {"type": "string"}, "description": "the files' full paths"}}}}]
