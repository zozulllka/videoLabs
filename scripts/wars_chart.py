import csv
import glob

import matplotlib.pyplot as plt

rows = []
for path in sorted(glob.glob("results_*.csv")):
    rows += list(csv.DictReader(open(path)))

print("| codec | target kb/s | actual kb/s | size (KB) | wall time (s) | CPU time (s) | VMAF |")
print("|---|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r['codec']} | {r['target_kbps']} | {r['actual_kbps']} | "
          f"{int(r['size_bytes']) / 1000:.0f} | {r['wall_s']} | {r['cpu_s']} | {r['vmaf']} |")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4))
for codec in ("vp8", "vp9", "h265", "av1"):
    pts = sorted(
        (float(r["actual_kbps"]), float(r["vmaf"]), float(r["wall_s"]))
        for r in rows if r["codec"] == codec
    )
    ax1.plot([p[0] for p in pts], [p[1] for p in pts], "o-", label=codec)
    ax2.plot([p[0] for p in pts], [p[2] for p in pts], "o-", label=codec)

ax1.set_xlabel("actual bitrate (kb/s)")
ax1.set_ylabel("VMAF")
ax1.set_title("Quality")
ax1.legend()
ax2.set_xlabel("actual bitrate (kb/s)")
ax2.set_ylabel("encoding time (s, wall clock, log scale)")
ax2.set_yscale("log")
ax2.set_title("Encoding time")
plt.tight_layout()
plt.savefig("codec_wars.png", dpi=150)
