"""A comma file read with the wrong delimiter must be caught, not shown as one column."""
from core.parsing import suggest_better_delimiter, detect_delimiter

CSV = ("Order ID,Region,Sales,Quantity,Discount,Profit\n" +
       "".join(f"CA-{i},West,{i*1.5},{i%5+1},0.2,{i*0.3}\n" for i in range(40))).encode()


def test_comma_file_read_as_semicolon_is_caught():
    fix = suggest_better_delimiter(CSV, ";")
    assert fix == {"delimiter": ",", "name": "comma", "columns": 6}


def test_comma_file_read_as_tab_is_caught():
    assert suggest_better_delimiter(CSV, "\t")["delimiter"] == ","


def test_correct_delimiter_needs_no_fix():
    assert suggest_better_delimiter(CSV, ",") is None


def test_pipe_file_is_suggested_pipe():
    data = CSV.replace(b",", b"|")
    assert suggest_better_delimiter(data, ",")["delimiter"] == "|"


def test_true_single_column_is_left_alone():
    data = b"name\n" + b"".join(f"item {i}\n".encode() for i in range(30))
    assert suggest_better_delimiter(data, ",") is None


def test_auto_detect_picks_comma():
    assert detect_delimiter(CSV) == ","
