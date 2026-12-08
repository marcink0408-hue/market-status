import os
p = os.path.join("C:", os.path.sep, "Users", "Marcin", "Desktop", "moj-ai", "frontend-react", "src", "components", "marketStatus", "SignalsPanel.jsx")
with open(p, "r", encoding="utf-8") as f:
    lines = f.readlines()
print("total:", len(lines))
for i, l in enumerate(lines):
    print(f"{i+1}: [{l.rstrip()}]")
