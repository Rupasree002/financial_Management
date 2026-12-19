import pandas as pd


def dataframe_from_extracted_table(table):
    raw_headers = table.get("headers")
    headers = list(raw_headers) if isinstance(raw_headers, (list, tuple)) else []

    raw_rows = table.get("rows")
    rows = list(raw_rows) if isinstance(raw_rows, (list, tuple)) else []
    normalized_rows = []
    for row in rows:
        if row is None:
            normalized_rows.append([])
        elif isinstance(row, (list, tuple)):
            normalized_rows.append(list(row))
        else:
            normalized_rows.append([row])

    column_count = max(
        len(headers),
        max((len(row) for row in normalized_rows), default=0),
    )
    if not column_count or not normalized_rows:
        return None

    has_values = any(
        value is not None and (not isinstance(value, str) or value.strip())
        for row in normalized_rows
        for value in row
    )
    if not has_values:
        return None

    columns = []
    used_columns = set()
    for index in range(column_count):
        header = headers[index] if index < len(headers) else None
        base_name = str(header).strip() if header is not None else ""
        if not base_name:
            base_name = f"Column {index + 1}"

        column_name = base_name
        suffix = 2
        while column_name in used_columns:
            column_name = f"{base_name}_{suffix}"
            suffix += 1
        columns.append(column_name)
        used_columns.add(column_name)

    rectangular_rows = [
        row + [None] * (column_count - len(row))
        for row in normalized_rows
    ]
    return pd.DataFrame(rectangular_rows, columns=columns)
