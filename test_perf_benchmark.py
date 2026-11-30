import time
import io
import pandas as pd
from core.parsing import parse_csv_file
from streamlit.testing.v1 import AppTest

def benchmark_full():
    header = 'row_id,name,age,city,score,segment,notes\n'
    row = '1001,Alexander von Humboldt,35,San Francisco,98.5,Enterprise,"Quoted text, with comma, and details"\n'
    num_rows = 48000
    raw_csv = (header + row * num_rows).encode('utf-8')
    size_mb = len(raw_csv) / (1024 * 1024)
    print("=" * 80)
    print(f"DATA-SCOPE PERFORMANCE BENCHMARK ({size_mb:.2f} MB CSV · {num_rows:,} rows)")
    print("=" * 80)

    # 1. Parsing Benchmark (engine='python' vs engine='c')
    runs = 5
    times_py = []
    content = raw_csv.decode('utf-8')
    for _ in range(runs):
        t0 = time.perf_counter()
        _ = pd.read_csv(io.StringIO(content), dtype=str, keep_default_na=False, delimiter=',', engine='python')
        times_py.append(time.perf_counter() - t0)
    avg_py = sum(times_py) / runs

    times_c = []
    for _ in range(runs):
        t0 = time.perf_counter()
        df_c, err = parse_csv_file(raw_csv, delimiter=',', filename='bench.csv')
        times_c.append(time.perf_counter() - t0)
    avg_c = sum(times_c) / runs

    print(f"BEFORE: parse_csv_file (engine='python') : {avg_py:.4f} s (best: {min(times_py):.4f} s)")
    print(f"AFTER : parse_csv_file (engine='c')      : {avg_c:.4f} s (best: {min(times_c):.4f} s)")
    print(f"==> Raw Parsing Speedup: {avg_py / avg_c:.2f}x faster\n")

    # 2. Streamlit App Interaction Benchmark
    print("Running Streamlit App Benchmark...")
    at = AppTest.from_file("app.py", default_timeout=40)
    at.run()
    fu = [f for f in at.file_uploader if f.key == "single_main_uploader"][0]

    # Initial Upload Run
    t0_up = time.perf_counter()
    fu.upload("large_bench.csv", raw_csv)
    at.run()
    t_initial_load = time.perf_counter() - t0_up
    print(f"Initial File Upload & Cold Profile Run   : {t_initial_load:.4f} s")

    # Repeat Interaction: Toggle Filter (Cached Run)
    cb = [c for c in at.checkbox if c.key == "single_filter_space_only"][0]
    t0_rerun = time.perf_counter()
    cb.check()
    at.run()
    t_cached_rerun = time.perf_counter() - t0_rerun
    print(f"AFTER : Filter Toggle Rerun (Cached)     : {t_cached_rerun:.4f} s")

    # Second Filter Toggle (Uncheck)
    t0_rerun2 = time.perf_counter()
    cb.uncheck()
    at.run()
    t_cached_rerun2 = time.perf_counter() - t0_rerun2
    print(f"AFTER : Second Filter Toggle (Cached)    : {t_cached_rerun2:.4f} s")
    print("=" * 80)

if __name__ == "__main__":
    benchmark_full()
