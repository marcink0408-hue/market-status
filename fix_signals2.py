import os
p = os.path.join("C:", os.path.sep, "Users", "Marcin", "Desktop", "moj-ai", "frontend-react", "src", "components", "marketStatus", "SignalsPanel.jsx")
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()
# lines[98] is line 99 "        }", change to "        )}"
assert lines[98].rstrip() == "        }", repr(lines[98])
lines[98] = "        )}\n"
with open(p, "w", encoding="utf-8") as f:
    f.writelines(lines)
print("OK")
with open(p, "r", encoding="utf-8") as f:
    for i, l in enumerate(f.readlines()[96:103], start=97):
        print(f"{i}: [{l.rstrip()}]")
