import os
p = os.path.join("C:", os.path.sep, "Users", "Marcin", "Desktop", "moj-ai", "frontend-react", "src", "components", "marketStatus", "SignalsPanel.jsx")
with open(p, "r", encoding="cp1250") as f:
    lines = f.readlines()
print("total:", len(lines))
for i, l in enumerate(lines[94:104], start=95):
    print(f"{i}: [{l.rstrip()}]")
