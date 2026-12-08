import os
p = os.path.join("C:", os.path.sep, "Users", "Marcin", "Desktop", "moj-ai", "frontend-react", "src", "components", "marketStatus", "SignalsPanel.jsx")
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()
# Find line with "            </div>" at index 95 (line 96) - closing signal-list
# Insert "          </div>" after it to close signals-section div from line 58
idx = 95  # line 96
assert lines[idx].rstrip() == "            </div>", repr(lines[idx])
lines.insert(idx + 1, "          </div>\n")
with open(p, "w", encoding="utf-8") as f:
    f.writelines(lines)
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()
    for i, l in enumerate(lines[94:106], start=95):
        print(f"{i+1}: [{l.rstrip()}]")
