"""Ranks the TaskHub threat register and checks it for gaps."""
import sys
import yaml

threats = yaml.safe_load(open(sys.argv[1]))
LEVEL = {1: "low", 2: "low", 3: "medium", 4: "medium", 6: "high", 9: "critical"}

for t in threats:
    t["risk"] = t["likelihood"] * t["impact"]
threats.sort(key=lambda t: (-t["risk"], t["id"]))

print(f"{'ID':4} {'Risk':9} {'STRIDE':23} {'Element':15} Ch.")
for t in threats:
    print(f"{t['id']:4} {LEVEL[t['risk']]:9} {t['stride']:23} "
          f"{t['element']:15} {t.get('chapter', '-')}")

stride = {"Spoofing", "Tampering", "Repudiation", "Information disclosure",
          "Denial of service", "Elevation of privilege"}
missing = stride - {t["stride"] for t in threats}
untreated = [t["id"] for t in threats
             if "chapter" not in t and "accepted" not in t]
print(f"\n{len(threats)} threats, "
      f"{sum(t['risk'] >= 6 for t in threats)} high or critical")
print("STRIDE categories without a threat:", ", ".join(sorted(missing)) or "none")
print("Threats without a treatment:", ", ".join(untreated) or "none")
