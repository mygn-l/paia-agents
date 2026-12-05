from links import TARGET, open_link, target

TOOLS = [{"name": "open_link", "run": lambda args: open_link(target(args)),
          "description": "Give the user a public link to a site running on this VM (by its port), to one of his websites (by its name), or to his code editor, "
                         "file manager, LibreOffice or Obsidian (editor, files, office, obsidian): the link goes to him on "
                         "Slack, or with how to log in to his work email. If it's already up, the link is sent again.",
          "inputSchema": {"type": "object", "required": ["target"], "properties": {"target": TARGET}}}]
