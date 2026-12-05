from links import TARGET, close_link, target

TOOLS = [{"name": "close_link", "run": lambda args: close_link(target(args)),
          "description": "Stop a public link once the user is done with it.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}}]
