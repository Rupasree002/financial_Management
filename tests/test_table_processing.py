from frontend.table_processing import dataframe_from_extracted_table


def test_empty_and_duplicate_headers_are_made_unique():
    frame = dataframe_from_extracted_table(
        {
            "headers": ["", "Revenue", "Revenue", "Revenue_2"],
            "rows": [[None, 100, 200, 300]],
        }
    )

    assert list(frame.columns) == [
        "Column 1",
        "Revenue",
        "Revenue_2",
        "Revenue_2_2",
    ]
    assert frame.iloc[0].tolist() == [None, 100, 200, 300]


def test_missing_headers_and_different_row_lengths_are_normalized():
    frame = dataframe_from_extracted_table(
        {"headers": None, "rows": [[1, 2], [3], [4, 5, 6]]}
    )

    assert list(frame.columns) == ["Column 1", "Column 2", "Column 3"]
    assert frame.values.tolist() == [
        [1, 2, None],
        [3, None, None],
        [4, 5, 6],
    ]


def test_missing_or_empty_table_data_returns_none():
    assert dataframe_from_extracted_table({}) is None
    assert dataframe_from_extracted_table({"headers": ["A"], "rows": []}) is None
    assert dataframe_from_extracted_table(
        {"headers": ["A", "B"], "rows": [["", None], []]}
    ) is None
