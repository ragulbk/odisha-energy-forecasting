"""Prints file names, sizes, row counts, column names and types. NO data values. Safe to paste into a chat."""
import glob, os, pyarrow.parquet as pq, sys
root = sys.argv[1] if len(sys.argv) > 1 else "data"
for p in sorted(glob.glob(f"{root}/**/*.parquet", recursive=True)):
    pf = pq.ParquetFile(p); print(p, f"{os.path.getsize(p)/2**20:.1f} MB", pf.metadata.num_rows, "rows")
    for f in pf.schema_arrow: print("   ", f.name, f.type)
