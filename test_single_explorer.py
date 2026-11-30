import sys
from streamlit.testing.v1 import AppTest

sys.stdout.reconfigure(encoding='utf-8')

def test_single_mode():
    print("=" * 80)
    print("TESTING SINGLE DATASET EXPLORER")
    print("=" * 80)

    with open("M3C4_BEFORE.csv", "rb") as f:
        data = f.read()

    at = AppTest.from_file("app.py", default_timeout=20)
    at.run()

    # Upload file in main uploader
    # In single mode, file_uploader[0] is sidebar or main uploader
    print("File uploaders in single mode:", len(at.file_uploader))
    # Let's find single_main_uploader
    main_fu = [fu for fu in at.file_uploader if fu.key == "single_main_uploader"][0]
    main_fu.upload("M3C4_BEFORE.csv", data)
    at.run()

    print("Metrics in single mode:")
    for m in at.metric:
        print(f" - {m.label}: {m.value}")

    metrics_dict = {m.label: m.value for m in at.metric}
    assert metrics_dict.get("Total Rows") == "6"
    assert metrics_dict.get("Total Columns") == "6"
    assert metrics_dict.get("Empty / NaN Cells") == "3"
    assert metrics_dict.get("Space-Only Cells") == "0"
    assert metrics_dict.get("Duplicate Rows") == "0"

    print("Dataframes in single mode:", len(at.dataframe))
    # DataFrame 0 is preview (or duplicates if any), DataFrame 1 is column analysis, DataFrame 2 is exact totals
    for i, df in enumerate(at.dataframe):
        print(f"DataFrame {i} shape: {df.value.shape}")

    print("All single dataset explorer tests PASSED!")
    return True

if __name__ == "__main__":
    test_single_mode()
