import glob
import json

rows = []
for path in glob.glob("gop_g*_bf*.json"):
    d = json.load(open(path))
    bt = d["by_type"]
    rows.append((
        d["g"], d["bf"], d["frame_count"], d["total_bytes"],
        bt.get("I", {}).get("count", 0), bt.get("P", {}).get("count", 0), bt.get("B", {}).get("count", 0),
        bt.get("I", {}).get("avg_bytes", 0), bt.get("P", {}).get("avg_bytes", 0), bt.get("B", {}).get("avg_bytes", 0),
    ))

print(f"{'g':>4} {'bf':>3} {'frames':>6} {'total':>9} {'#I':>4} {'#P':>4} {'#B':>4} {'avgI':>8} {'avgP':>8} {'avgB':>8}")
for r in sorted(rows):
    print(f"{r[0]:>4} {r[1]:>3} {r[2]:>6} {r[3]:>9} {r[4]:>4} {r[5]:>4} {r[6]:>4} {r[7]:>8} {r[8]:>8} {r[9]:>8}")
