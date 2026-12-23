"""Report the character count of the submission summary blockquote."""
from pathlib import Path
import re
import sys

text = Path(__file__).resolve().parent.parent.joinpath("docs/project_summary.md").read_text(encoding="utf-8")
match = re.search(r"## Project summary[^\n]*\n\n((?:> .*\n?)+)", text)
if not match:
    print("Summary blockquote not found", file=sys.stderr)
    sys.exit(1)
summary = "\n".join(line[2:] if line.startswith("> ") else line.lstrip(">")
                    for line in match.group(1).strip().splitlines())
summary = re.sub(r"\s+", " ", summary).strip()
print(f"Summary characters: {len(summary)}")
print(summary)
sys.exit(0 if 50 <= len(summary) <= 1200 else 1)
