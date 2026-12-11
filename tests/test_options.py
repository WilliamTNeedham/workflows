# docs/tests.md
import tempfile
import unittest
from pathlib import Path

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.tool import Context, Inputs
from workflow.tools.append_fields import FIRST_ROW, AppendFields
from workflow.tools.cleanse import Cleanse
from workflow.tools.cross_tab import DESCENDING, CrossTab
from workflow.tools.date_time import DateTime
from workflow.tools.input_data import InputData
from workflow.tools.json_parse import JsonParse
from workflow.tools.output_data import OutputData
from workflow.tools.record_id import RecordId
from workflow.tools.running_total import RunningTotal
from workflow.tools.select import Select
from workflow.tools.summarize import Summarize
from workflow.tools.text_input import TextInput
from workflow.tools.text_to_columns import TextToColumns
from workflow.tools.transpose import Transpose
from workflow.tools.union import Union
from workflow.tools.unnest import Unnest
from workflow.tools.join import Join
from workflow.tools.lookup import ALL, LAST, Lookup
from workflow.tools.transpose_table import TransposeTable
from workflow.tools.window import Window
from support import run_tool

ORDERS = pl.DataFrame({"id": [1, 2, 3, 4], "code": ["a", "B ", "c", None], "amount": [10.0, 20.0, 30.0, 40.0]})
CODES = pl.DataFrame({"code": ["a", "b", "b", "z"], "name": ["Apple", "Banana", "Berry", "Zed"], "amount": [1, 2, 3, 4]})


class LookupTests(unittest.TestCase):
    def look(self, **config: object) -> pl.DataFrame:
        base = {"keys": [{"field": "code", "lookup": "code"}]}
        return run_tool(Lookup, {**base, **config}, **{"in": ORDERS, "lookup": CODES})["out"]

    def test_keeps_every_input_row_and_first_match(self) -> None:
        out = self.look(bring=["name"])
        self.assertEqual(out.columns, ["id", "code", "amount", "name"])
        self.assertEqual(out["name"].to_list(), ["Apple", None, None, None])

    def test_case_and_spaces_and_last_match(self) -> None:
        out = self.look(bring=["name"], ignore_case=True, trim=True, several=LAST)
        self.assertEqual(out["name"].to_list(), ["Apple", "Berry", None, None])

    def test_every_match_adds_rows_and_found_field(self) -> None:
        out = self.look(bring=["name"], ignore_case=True, trim=True, several=ALL, found="Found")
        self.assertEqual(out.height, 5)
        self.assertEqual(out["Found"].to_list(), [True, True, True, False, False])

    def test_clashing_names_get_prefix(self) -> None:
        out = self.look()
        self.assertEqual(out.columns, ["id", "code", "amount", "name", "Lookup_amount"])

    def test_needs_keys(self) -> None:
        with self.assertRaises(EngineError) as caught:
            run_tool(Lookup, {}, **{"in": ORDERS, "lookup": CODES})
        self.assertEqual(caught.exception.code, "missing_setting")


class TransposeTableTests(unittest.TestCase):
    def test_rows_become_columns(self) -> None:
        frame = pl.DataFrame({"metric": ["sales", "cost"], "jan": [1, 2], "feb": [3, 4]})
        out = run_tool(TransposeTable, {"header": "metric"}, **{"in": frame})["out"]
        self.assertEqual(out.columns, ["Field", "sales", "cost"])
        self.assertEqual(out.rows(), [("jan", 1, 2), ("feb", 3, 4)])

    def test_without_header_uses_prefix(self) -> None:
        frame = pl.DataFrame({"a": [1, 2]})
        out = run_tool(TransposeTable, {"name_field": ""}, **{"in": frame})["out"]
        self.assertEqual(out.columns, ["Column1", "Column2"])

    def test_duplicate_header(self) -> None:
        frame = pl.DataFrame({"h": ["x", "x"], "v": [1, 2]})
        with self.assertRaises(EngineError) as caught:
            run_tool(TransposeTable, {"header": "h"}, **{"in": frame})
        self.assertEqual(caught.exception.code, "duplicate_field")


class WindowTests(unittest.TestCase):
    FRAME = pl.DataFrame({"g": ["a", "a", "a", "b", "b"], "t": [1, 2, 3, 1, 2], "v": [1.0, 2.0, 3.0, 10.0, 20.0]})

    def win(self, **config: object) -> pl.DataFrame:
        return run_tool(Window, {"fields": ["v"], **config}, **{"in": self.FRAME})["out"]

    def test_moving_average_per_group(self) -> None:
        out = self.win(size=2, group_by=["g"], order_by="t")
        self.assertEqual(out["v_MovingAverage"].to_list(), [1.0, 1.5, 2.5, 10.0, 15.0])

    def test_full_window_only(self) -> None:
        out = self.win(size=2, full=True)
        self.assertEqual(out["v_MovingAverage"].to_list()[:2], [None, 1.5])

    def test_previous_and_change(self) -> None:
        self.assertEqual(self.win(function="Previous Value", group_by=["g"])["v_PreviousValue"].to_list(), [None, 1.0, 2.0, None, 10.0])
        self.assertEqual(self.win(function="Change from Previous")["v_ChangeFromPrevious"].to_list(), [None, 1.0, 1.0, 7.0, 10.0])

    def test_percent_of_group_total(self) -> None:
        out = self.win(function="Percent of Group Total", group_by=["g"], prefix="share_", suffix="_pct")
        self.assertEqual([round(x, 2) for x in out["share_v_pct"].to_list()], [16.67, 33.33, 50.0, 33.33, 66.67])

    def test_text_field_refused(self) -> None:
        with self.assertRaises(EngineError) as caught:
            self.win(fields=["g"])
        self.assertEqual(caught.exception.code, "not_number_field")


class JoinTests(unittest.TestCase):
    LEFT = pl.DataFrame({"k": ["a", "B", None, "c"], "x": [1, 2, 3, 4]})
    RIGHT = pl.DataFrame({"key": ["a", "b", None, "d"], "x": [10, 20, 30, 40]})

    def join(self, **config: object) -> dict[str, pl.DataFrame]:
        return run_tool(Join, {"keys": [{"left": "k", "right": "key"}], **config}, left=self.LEFT, right=self.RIGHT)

    def test_inner_with_three_outputs(self) -> None:
        out = self.join()
        self.assertEqual(out["joined"].columns, ["k", "x", "key", "Right_x"])
        self.assertEqual(out["joined"]["x"].to_list(), [1])
        self.assertEqual(out["left"]["x"].to_list(), [2, 3, 4])
        self.assertEqual(out["right"]["x"].to_list(), [20, 30, 40])

    def test_kinds(self) -> None:
        self.assertEqual(self.join(kind="Left Outer")["joined"].height, 4)
        self.assertEqual(self.join(kind="Right Outer")["joined"].height, 4)
        self.assertEqual(self.join(kind="Full Outer")["joined"].height, 7)
        self.assertEqual(self.join(kind="Left Anti")["joined"]["x"].to_list(), [2, 3, 4])
        self.assertEqual(self.join(kind="Right Anti")["joined"]["x"].to_list(), [20, 30, 40])

    def test_case_and_null_matching(self) -> None:
        self.assertEqual(self.join(ignore_case=True)["joined"].height, 2)
        self.assertEqual(self.join(nulls_match=True)["joined"].height, 2)

    def test_merge_keys_status_and_fields(self) -> None:
        out = self.join(kind="Full Outer", merge_keys=True, indicator="Match", right_fields=["key"], suffix="_r", prefix="")["joined"]
        self.assertEqual(out.columns, ["k", "x", "Match"])
        self.assertEqual(sorted(out["Match"].to_list()), ["Both", "Left only", "Left only", "Left only", "Right only", "Right only", "Right only"])
        self.assertIn("d", out["k"].to_list())

    def test_clash_suffix(self) -> None:
        out = self.join(prefix="", suffix="_r")["joined"]
        self.assertEqual(out.columns, ["k", "x", "key", "x_r"])


def write(tool_config: dict[str, object], frame: pl.DataFrame, folder: Path) -> None:
    config = OutputData.configure(tool_config)
    OutputData.build(config, Inputs({"in": [frame.lazy()]}), Context(folder))
    OutputData.sink(config, frame, Context(folder))


class ReadFileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def read(self, **config: object) -> pl.DataFrame:
        return run_tool(InputData, config)["out"]

    def test_csv_options(self) -> None:
        (self.folder / "a.csv").write_text("title\nx;y\n1,5;NA\n2,5;3\n", encoding="utf-8")
        out = self.read(path=str(self.folder / "a.csv"), skip_rows=1, decimal_comma=True, null_values="NA")
        self.assertEqual(out.rows(), [(1.5, None), (2.5, 3)])

    def test_folder_pattern_file_name_and_limit(self) -> None:
        (self.folder / "sub").mkdir()
        for name, value in (("a.csv", 1), ("b.csv", 2), ("sub/c.csv", 3)):
            (self.folder / name).write_text("v\n" + str(value) + "\n", encoding="utf-8")
        (self.folder / "~$lock.csv").write_text("v\n9\n", encoding="utf-8")
        self.assertEqual(self.read(path=str(self.folder))["v"].to_list(), [1, 2])
        out = self.read(path=str(self.folder / "*.csv"), subfolders=True, add_file_name=True)
        self.assertEqual(out.rows(), [("a.csv", 1), ("b.csv", 2), ("c.csv", 3)])
        self.assertEqual(self.read(path=str(self.folder), max_rows=1).height, 1)

    def test_mixed_formats_and_no_files(self) -> None:
        (self.folder / "a.csv").write_text("v\n1\n", encoding="utf-8")
        pl.DataFrame({"v": [2]}).write_parquet(self.folder / "b.parquet")
        with self.assertRaises(EngineError) as raised:
            self.read(path=str(self.folder))
        self.assertEqual(raised.exception.code, "mixed_formats")
        self.assertEqual(self.read(path=str(self.folder), format="parquet")["v"].to_list(), [2])
        with self.assertRaises(EngineError) as raised:
            self.read(path=str(self.folder / "*.json"))
        self.assertEqual(raised.exception.code, "no_files")

    def test_excel_sheets_columns_and_state(self) -> None:
        book = self.folder / "book.xlsx"
        import xlsxwriter
        workbook = xlsxwriter.Workbook(str(book))
        for sheet, value in (("One", 1), ("Two", 2)):
            page = workbook.add_worksheet(sheet)
            page.write_row(0, 0, ["a", "b", "c"])
            page.write_row(1, 0, [value, value * 10, value * 100])
        workbook.close()
        out = self.read(path=str(book), all_sheets=True)
        self.assertEqual(out.rows(), [("One", 1, 10, 100), ("Two", 2, 20, 200)])
        self.assertEqual(self.read(path=str(book), sheet="Two", excel_columns="A, C").rows(), [(2, 200)])
        state = InputData.state(InputData.configure({"path": str(book)}), Context(self.folder))
        self.assertEqual(state.values["format"], "excel")
        self.assertEqual(state.choices["sheet"], ["One", "Two"])
        with self.assertRaises(EngineError) as raised:
            self.read(path=str(book), excel_columns="1-3")
        self.assertEqual(raised.exception.code, "bad_range")

    def test_json_records_path(self) -> None:
        (self.folder / "a.json").write_text('{"data": {"items": [{"x": 1}, {"x": 2}]}}', encoding="utf-8")
        self.assertEqual(self.read(path=str(self.folder / "a.json"), records_path="data.items")["x"].to_list(), [1, 2])


class WriteFileTests(unittest.TestCase):
    FRAME = pl.DataFrame({"region": ["N", "S", "N"], "amount": [1.25, 2.5, None]})

    def setUp(self) -> None:
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_csv_options(self) -> None:
        write({"path": "out.csv", "delimiter": ";", "decimal_comma": True, "null_text": "NULL", "line_ending": "crlf", "encoding": "utf-8-bom"}, self.FRAME, self.folder)
        data = (self.folder / "out.csv").read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(data[3:].decode("utf-8"), "region;amount\r\nN;1,25\r\nS;2,5\r\nN;NULL\r\n")

    def test_append_fail_and_split(self) -> None:
        write({"path": "out.csv"}, self.FRAME, self.folder)
        write({"path": "out.csv", "exists": "append"}, self.FRAME, self.folder)
        self.assertEqual(pl.read_csv(self.folder / "out.csv").height, 6)
        with self.assertRaises(EngineError) as raised:
            write({"path": "out.csv", "exists": "fail"}, self.FRAME, self.folder)
        self.assertEqual(raised.exception.code, "file_exists")
        with self.assertRaises(EngineError) as raised:
            write({"path": "out.parquet", "exists": "append"}, self.FRAME, self.folder)
        self.assertEqual(raised.exception.code, "append_unsupported")
        write({"path": "part.csv", "split_by": "region"}, self.FRAME, self.folder)
        self.assertEqual(pl.read_csv(self.folder / "part_N.csv").height, 2)
        self.assertEqual(pl.read_csv(self.folder / "part_S.csv").height, 1)

    def test_excel_and_parquet_and_json(self) -> None:
        write({"path": "out.xlsx", "sheet": "Data", "table_style": "medium", "autofit": True, "freeze_header": True}, self.FRAME, self.folder)
        self.assertEqual(pl.read_excel(self.folder / "out.xlsx", sheet_name="Data").height, 3)
        write({"path": "out.parquet", "compression": "gzip", "row_group_size": 2}, self.FRAME, self.folder)
        self.assertTrue(pl.read_parquet(self.folder / "out.parquet").equals(self.FRAME))
        write({"path": "out.json", "pretty": True}, self.FRAME, self.folder)
        self.assertIn("\n  ", (self.folder / "out.json").read_text(encoding="utf-8"))

    def test_state_detects_format(self) -> None:
        self.assertEqual(OutputData.state({"path": "x.parquet"}, Context(self.folder)).values["format"], "parquet")


class EnterDataTests(unittest.TestCase):
    def test_detects_tab_delimiter(self) -> None:
        out = run_tool(TextInput, {"data": "a\tb\n1\t2\n"})["out"]
        self.assertEqual(out.rows(), [(1, 2)])


class ShapeToolTests(unittest.TestCase):
    def test_union_modes_types_and_source(self) -> None:
        one = pl.DataFrame({"a": [1], "b": ["x"]})
        two = pl.DataFrame({"a": ["2"], "c": [True]})
        out = run_tool(Union, {"mode": "Only fields in every input", "types": "Convert to text", "source": "From", "labels": "First"}, **{"in": [one, two]})["out"]
        self.assertEqual(out.rows(), [("1", "First"), ("2", "Input 2")])
        with self.assertRaises(EngineError) as raised:
            run_tool(Union, {"types": "Stop with an error"}, **{"in": [one, two]})
        self.assertEqual(raised.exception.code, "append_type_mismatch")

    def test_group_by_order(self) -> None:
        frame = pl.DataFrame({"k": ["b", "a", "b"], "v": [1, 2, 3]})
        out = run_tool(Summarize, {"fields": [{"field": "k", "action": "Group By"}, {"field": "v", "action": "Sum"}], "order": DESCENDING}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [("b", 4), ("a", 2)])

    def test_pivot_options(self) -> None:
        frame = pl.DataFrame({"g": [1, 1, 2], "h": ["x", None, "y"], "v": [5, 6, 7]})
        config = {"group": ["g"], "header": "h", "value": "v", "order": DESCENDING, "fill": "0", "prefix": "P_", "null_header": "None"}
        out = run_tool(CrossTab, config, **{"in": frame})["out"]
        self.assertEqual(out.columns, ["g", "P_y", "P_x", "P_None"])
        self.assertEqual(out.rows(), [(1, 0, 5, 6), (2, 7, 0, 0)])

    def test_unpivot_types_and_empty_values(self) -> None:
        frame = pl.DataFrame({"id": [1, 2], "a": [1, None], "b": [1.5, 2.5]})
        out = run_tool(Transpose, {"keys": ["id"], "drop_nulls": True}, **{"in": frame})["out"]
        self.assertEqual(out["Value"].dtype, pl.Float64)
        self.assertEqual(out.height, 3)
        text = run_tool(Transpose, {"keys": ["id"], "value_type": "Always text"}, **{"in": frame})["out"]
        self.assertEqual(text["Value"].dtype, pl.String)

    def test_running_total_options(self) -> None:
        frame = pl.DataFrame({"t": [3, 1, 2, 4], "v": [1, 2, None, 4]})
        run = lambda **config: run_tool(RunningTotal, {"fields": ["v"], **config}, **{"in": frame})["out"]["RunTot_v"].to_list()
        self.assertEqual(run(), [1, 3, None, 7])
        self.assertEqual(run(nulls="Repeat the previous value"), [1, 3, 3, 7])
        self.assertEqual(run(direction="Bottom to top"), [7, 6, None, 4])
        self.assertEqual(run(order_by="t"), [3, 2, None, 7])
        self.assertEqual(run(function="Max"), [1, 2, None, 4])
        self.assertEqual(run(function="Count"), [1, 2, None, 3])

    def test_cross_join_options(self) -> None:
        target = pl.DataFrame({"a": [1, 2]})
        source = pl.DataFrame({"a": [9, 8], "b": [7, 6]})
        out = run_tool(AppendFields, {"rows": FIRST_ROW, "prefix": "s_", "suffix": ""}, target=target, source=source)["out"]
        self.assertEqual(out.rows(), [(1, 9, 7), (2, 9, 7)])
        self.assertEqual(out.columns, ["a", "s_a", "b"])
        self.assertEqual(run_tool(AppendFields, {"fields": ["b"]}, target=target, source=source)["out"].shape, (4, 2))

    def test_row_number_after_field(self) -> None:
        frame = pl.DataFrame({"a": [1], "b": [2]})
        out = run_tool(RecordId, {"position": "After a field", "after": "a", "format": "Text with leading zeros", "width": 3, "prefix": "N"}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [(1, "N001", 2)])


class TextToolTests(unittest.TestCase):
    def test_select_rename_rules(self) -> None:
        frame = pl.DataFrame({"sales_q1": [1], "sales_q2": [2], "id": [3]})
        config = {"name_rule": "Keep names that", "name_how": "Begin with", "name_text": "SALES", "find": "sales_", "replace_with": "", "prefix": "q_", "rename_case": "UPPER"}
        out = run_tool(Select, config, **{"in": frame})["out"]
        self.assertEqual(out.columns, ["Q_Q1", "Q_Q2"])

    def test_split_positions_and_names(self) -> None:
        frame = pl.DataFrame({"code": ["AB12345", "C"]})
        out = run_tool(TextToColumns, {"field": "code", "method": "By positions", "positions": "2, 4", "names": "a, b", "keep": False}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [("AB", "12", "345"), ("C", None, None)])
        self.assertEqual(out.columns, ["a", "b", "code_3"])

    def test_clean_values_removals(self) -> None:
        frame = pl.DataFrame({"t": ["a1-b2!"], "n": [None]}, schema={"t": pl.String, "n": pl.Int64})
        out = run_tool(Cleanse, {"remove_digits": True, "remove_punctuation": True, "zero_nulls": True}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [("ab", 0)])
        self.assertEqual(run_tool(Cleanse, {"fields": ["t"], "remove_letters": True}, **{"in": frame})["out"]["t"].to_list(), ["1-2!"])

    def test_convert_dates_styles_numbers_and_zones(self) -> None:
        from datetime import date, datetime
        frame = pl.DataFrame({"t": ["31/12/2024"], "n": [45658], "d": [datetime(2024, 1, 1, 12)]})
        convert = lambda **config: run_tool(DateTime, config, **{"in": frame})["out"]
        self.assertEqual(convert(field="t", style="Day first (31/12/2024)")["t"].to_list(), [date(2024, 12, 31)])
        self.assertEqual(convert(field="t", style="Custom format", format="dd/MM/yyyy")["t"].to_list(), [date(2024, 12, 31)])
        self.assertEqual(convert(field="n", direction="Number to date/time")["n"].to_list(), [date(2025, 1, 1)])
        self.assertEqual(convert(field="d", direction="Date/time to text", style="Long (31 December 2024)")["d"].to_list(), ["01 January 2024"])
        zoned = convert(field="d", direction="Change time zone", zone="UTC", to_zone="Asia/Tokyo", drop_zone=True)
        self.assertEqual(zoned["d"].to_list(), [datetime(2024, 1, 1, 21)])
        with self.assertRaises(EngineError) as raised:
            convert(field="d", direction="Change time zone", zone="Mars/Base")
        self.assertEqual(raised.exception.code, "bad_value")

    def test_parse_json_extract_levels_and_invalid(self) -> None:
        frame = pl.DataFrame({"j": ['{"a": {"b": 1}, "c": [1, 2]}', "oops"]})
        extract = {"mode": "Extract values by path", "paths": [{"path": "a.b", "name": "", "type": "Int64"}, {"path": "c[1]", "name": "second", "type": ""}], "drop_source": True}
        out = run_tool(JsonParse, {"field": "j", **extract}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [(1, "2"), (None, None)])
        with self.assertRaises(EngineError) as raised:
            run_tool(JsonParse, {"field": "j"}, **{"in": frame})
        self.assertEqual(raised.exception.code, "bad_json")
        out = run_tool(JsonParse, {"field": "j", "invalid": "Leave empty", "levels": 0}, **{"in": frame})["out"]
        self.assertEqual(out.columns, ["j.a.b", "j.c"])

    def test_expand_record_levels_and_missing_keys(self) -> None:
        frame = pl.DataFrame({"r": [{"a": {"b": 1}, "c": 2}]})
        self.assertEqual(run_tool(Unnest, {"levels": 0}, **{"in": frame})["out"].columns, ["r.a.b", "r.c"])
        out = run_tool(Unnest, {"keys": "c\nz", "missing": "Fill with empty values"}, **{"in": frame})["out"]
        self.assertEqual(out.rows(), [(2, None)])


if __name__ == "__main__":
    unittest.main()
