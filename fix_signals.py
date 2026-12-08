import os
p = os.path.join("C:", os.path.sep, "Users", "Marcin", "Desktop", "moj-ai", "frontend-react", "src", "components", "marketStatus", "SignalsPanel.jsx")
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()
assert lines[44].rstrip().endswith(")}"), repr(lines[44])
lines.insert(45, "        }\n")
with open(p, "w", encoding="utf-8") as f:
    f.writelines(lines)
print("OK, wstawiono } po linii 45. Nowa liczba:", len(lines))
