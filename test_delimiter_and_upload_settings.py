import sys
sys.stdout.reconfigure(encoding='utf-8')
from streamlit.testing.v1 import AppTest

def test_delimiter_and_upload():
    print("=" * 80)
    print("TESTING CSV DELIMITER SELECTION & UPLOAD BEHAVIOR")
    print("=" * 80)

    # 1. Test Comma-delimited CSV
    comma_csv = b"col1,col2,col3\n10,20,30\n40,50,60\n"
    at_comma = AppTest.from_file("app.py", default_timeout=20)
    at_comma.run()

    main_fu = [fu for fu in at_comma.file_uploader if fu.key == "single_main_uploader"][0]
    main_fu.upload("comma_data.csv", comma_csv)
    at_comma.run()

    metrics = {m.label: m.value for m in at_comma.metric}
    print("Comma CSV parsed with Comma delimiter:")
    print(" - Total Rows:", metrics.get("Total Rows"), "(Expected: 2)")
    print(" - Total Columns:", metrics.get("Total Columns"), "(Expected: 3)")
    assert metrics.get("Total Rows") == "2"
    assert metrics.get("Total Columns") == "3"

    # 2. Test Semicolon-delimited CSV
    semicolon_csv = b"colA;colB;colC;colD\n100;200;300;400\n500;600;700;800\n"
    at_semi = AppTest.from_file("app.py", default_timeout=20)
    at_semi.run()

    # Find the delimiter radio on the main page
    delim_radio = [r for r in at_semi.radio if r.key == "single_delim_radio"][0]
    delim_radio.set_value("Semicolon (;)")
    at_semi.run()

    main_fu_semi = [fu for fu in at_semi.file_uploader if fu.key == "single_main_uploader"][0]
    main_fu_semi.upload("semi_data.csv", semicolon_csv)
    at_semi.run()

    metrics_semi = {m.label: m.value for m in at_semi.metric}
    print("\nSemicolon CSV parsed with Semicolon delimiter:")
    print(" - Total Rows:", metrics_semi.get("Total Rows"), "(Expected: 2)")
    print(" - Total Columns:", metrics_semi.get("Total Columns"), "(Expected: 4)")
    assert metrics_semi.get("Total Rows") == "2"
    assert metrics_semi.get("Total Columns") == "4"

    print("\nBoth Comma and Semicolon parsing verified successfully!")
    return True

if __name__ == "__main__":
    success = test_delimiter_and_upload()
    sys.exit(0 if success else 1)
