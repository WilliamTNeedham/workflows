# docs/tests.md
import unittest
from datetime import date, datetime, time, timedelta

import polars as pl

from workflow.engine.messages import EngineError
from workflow.formula.compiler import compile_expression
from workflow.formula.lexer import field_reference, text_literal, tokenize
from workflow.formula.parser import Binary, Conditional, parse
from workflow.formula.rows import row_resolver

FRAME = pl.DataFrame(
    {
        "a": [1, 2, None],
        "b": [10.0, 20.0, 30.0],
        "s": ["Hello", "World", None],
        "d": ["2024-01-31", "2024-03-01", None],
    }
)


def evaluate(source: str) -> list[object]:
    return FRAME.select(compile_expression(source, FRAME.columns).alias("x")).to_series().to_list()


def failure(source: str) -> str:
    try:
        compile_expression(source, FRAME.columns)
    except EngineError as error:
        return error.code
    return ""


class ParserTests(unittest.TestCase):
    def test_precedence(self) -> None:
        tree = parse("1 + 2 * 3")
        self.assertIsInstance(tree, Binary)
        self.assertEqual(tree.operator, "add")
        self.assertEqual(tree.right.operator, "mul")

    def test_conditional(self) -> None:
        tree = parse("IF [a] THEN 1 ELSEIF [b] THEN 2 ELSE 3 ENDIF")
        self.assertIsInstance(tree, Conditional)
        self.assertEqual(len(tree.branches), 2)

    def test_keywords_ignore_case(self) -> None:
        self.assertEqual(parse("if true then 1 endif").otherwise, None)


class EvaluationTests(unittest.TestCase):
    def test_arithmetic(self) -> None:
        self.assertEqual(evaluate("[a] + [b] * 2 - 1"), [20.0, 41.0, None])
        self.assertEqual(evaluate("-[a] % 2"), [1, 0, None])

    def test_text(self) -> None:
        self.assertEqual(evaluate("[s] + '!'"), ["Hello!", "World!", None])
        self.assertEqual(evaluate("Upper(Left([s], 3))"), ["HEL", "WOR", None])
        self.assertEqual(evaluate("Concat([s], '-', [a])"), ["Hello-1", "World-2", "-"])
        self.assertEqual(evaluate("Find([s], 'o')"), [4, 1, -1])

    def test_logic(self) -> None:
        self.assertEqual(evaluate("[a] = 1 OR [b] >= 30"), [True, False, True])
        self.assertEqual(evaluate("NOT [a] = 1 AND [b] < 30"), [False, True, False])
        self.assertEqual(evaluate("NOT [a] = 1 OR [b] < 30"), [True, True, None])
        self.assertEqual(evaluate("IF [a] = 1 THEN 'one' ELSEIF [a] = 2 THEN 'two' ELSE 'other' ENDIF"), ["one", "two", "other"])
        self.assertEqual(evaluate("IIF(IsNull([a]), 0, [a])"), [1, 2, 0])
        self.assertEqual(evaluate("In([a], 2, 3)"), [False, True, None])

    def test_dates(self) -> None:
        self.assertEqual(evaluate("DateAdd(ToDate([d]), 1, 'months')"), [date(2024, 2, 29), date(2024, 4, 1), None])
        self.assertEqual(evaluate("DateDiff(ToDate([d]), ToDate('2024-03-31'), 'days')"), [60, 30, None])
        self.assertEqual(evaluate("Year(ToDate([d]))"), [2024, 2024, None])

    def test_comments(self) -> None:
        self.assertEqual(evaluate("[a] // the id\n + 1"), [2, 3, None])


LIBRARY = pl.DataFrame(
    {
        "t": ["a,b,c", "x", None, "k\x01l"],
        "d": [date(2024, 2, 10), date(2023, 12, 31), None, date(2024, 1, 1)],
        "l": [[1, 2, 3], [], None, [5, 5]],
        "j": ['{"a":{"b":1},"t":"x"}', '{"a":{"b":2}}', None, "bad"],
        "f": [1.5, -2.7, None, 3.0],
        "r": [{"k": 1}, {"k": 2}, None, {"k": 4}],
        "n": [1, 2, 3, None],
    }
)


def library(source: str) -> list[object]:
    return LIBRARY.select(compile_expression(source, LIBRARY.columns).alias("x")).to_series().to_list()


class LibraryTests(unittest.TestCase):
    def test_text(self) -> None:
        self.assertEqual(library("Clean([t])"), ["a,b,c", "x", None, "kl"])
        self.assertEqual(library("TextBefore([t], ',')"), ["a", None, None, None])
        self.assertEqual(library("TextAfter([t], ',')"), ["b,c", None, None, None])
        self.assertEqual(library("TextBetween('id[42]end', '[', ']')"), ["42"])
        self.assertEqual(library("Split([t], ',')")[:2], [["a", "b", "c"], ["x"]])
        self.assertEqual(library("CountMatches([t], ',')"), [2, 0, None, 0])

    def test_math(self) -> None:
        self.assertEqual(library("Trunc([f])"), [1.0, -2.0, None, 3.0])
        self.assertEqual(library("IsEven([n])"), [False, True, False, None])
        self.assertEqual(library("IsOdd([n])"), [True, False, True, None])
        self.assertEqual(library("Log(100, 10)")[0], 2.0)
        self.assertAlmostEqual(library("Pi()")[0], 3.14159, places=4)
        self.assertEqual(library("Clip([f], 0, 2)"), [1.5, 0.0, None, 2.0])

    def test_dates(self) -> None:
        self.assertEqual(library("DayOfYear([d])"), [41, 365, None, 1])
        self.assertEqual(library("WeekOfYear([d])"), [6, 52, None, 1])
        self.assertEqual(library("DayName([d])"), ["Saturday", "Sunday", None, "Monday"])
        self.assertEqual(library("MonthName([d])"), ["February", "December", None, "January"])
        self.assertEqual(library("StartOfMonth([d])")[0], date(2024, 2, 1))
        self.assertEqual(library("EndOfMonth([d])")[0], date(2024, 2, 29))
        self.assertEqual(library("StartOfYear([d])")[1], date(2023, 1, 1))
        self.assertEqual(library("EndOfYear([d])")[1], date(2023, 12, 31))
        self.assertEqual(library("IsWeekend([d])"), [True, True, None, False])
        self.assertEqual(library("DaysInMonth([d])"), [29, 31, None, 31])
        self.assertEqual(library("MakeDate(2024, [n], 1)"), [date(2024, 1, 1), date(2024, 2, 1), date(2024, 3, 1), None])
        self.assertEqual(library("MakeDate(2024, 2, 30)"), [None])

    def test_conversion_json_record(self) -> None:
        self.assertEqual(library("ToBoolean('Yes')")[0], True)
        self.assertEqual(library("ToBoolean([n])"), [True, None, None, None])
        self.assertEqual(library("JsonGet([j], 'a.b')"), ["1", "2", None, None])
        self.assertEqual(library("JsonGet([j], '$.t')"), ["x", None, None, None])
        self.assertEqual(library("JsonGet([j], 'a')")[0], '{"b":1}')
        self.assertEqual(library("JsonEncode([l])"), ["[1,2,3]", "[]", "null", "[5,5]"])
        self.assertEqual(library("JsonEncode([n])"), ["1", "2", "3", "null"])
        self.assertEqual(library("Field([r], 'k')"), [1, 2, None, 4])

    def test_lists(self) -> None:
        self.assertEqual(library("ListLength([l])"), [3, 0, None, 2])
        self.assertEqual(library("ListGet([l], 1)"), [2, None, None, 5])
        self.assertEqual(library("ListGet([l], 0 - 1)"), [3, None, None, 5])
        self.assertEqual(library("ListFirst([l])"), [1, None, None, 5])
        self.assertEqual(library("ListLast([l])"), [3, None, None, 5])
        self.assertEqual(library("ListJoin([l], '|')"), ["1|2|3", "", None, "5|5"])
        self.assertEqual(library("ListContains([l], 5)"), [False, False, None, True])
        self.assertEqual(library("ListSum([l])"), [6, 0, None, 10])
        self.assertEqual(library("ListMin([l])"), [1, None, None, 5])
        self.assertEqual(library("ListMax([l])"), [3, None, None, 5])
        self.assertEqual(library("ListMean([l])"), [2.0, None, None, 5.0])
        self.assertEqual(library("ListSort(ListUnique([l]))"), [[1, 2, 3], [], None, [5]])


MOMENTS = pl.DataFrame(
    {
        "when": [datetime(2024, 1, 2, 3, 4, 5), None],
        "at": [time(13, 5, 7), None],
        "span": [timedelta(days=1, hours=12), None],
        "flag": [True, None],
    }
)


def moments(source: str) -> list[object]:
    return MOMENTS.select(compile_expression(source, MOMENTS.columns).alias("x")).to_series().to_list()


class MomentTests(unittest.TestCase):
    def test_date_and_time_parts(self) -> None:
        self.assertEqual(moments("DateOnly([when])"), [date(2024, 1, 2), None])
        self.assertEqual(moments("TimeOnly([when])"), [time(3, 4, 5), None])
        self.assertEqual(moments("Hour([when])"), [3, None])
        self.assertEqual(moments("Minute([when])"), [4, None])
        self.assertEqual(moments("Second([when])"), [5, None])
        self.assertEqual(moments("Hour([at])"), [13, None])
        self.assertEqual(moments("Minute([at])"), [5, None])
        self.assertEqual(moments("Second([at])"), [7, None])

    def test_durations(self) -> None:
        self.assertEqual(moments("TotalDays([span])"), [1.5, None])
        self.assertEqual(moments("TotalHours([span])"), [36.0, None])
        self.assertEqual(moments("TotalMinutes([span])"), [2160.0, None])
        self.assertEqual(moments("TotalSeconds([span])"), [129600.0, None])
        self.assertEqual(moments("TotalDays([when] - ToDateTime('2024-01-01 03:04:05'))"), [1.0, None])

    def test_not(self) -> None:
        self.assertEqual(moments("Not([flag])"), [False, None])
        self.assertEqual(moments("NOT [flag]"), [False, None])


ODD = pl.DataFrame({"a]b": [1, 2], "]]": [3, 4], "it's": ["x", "y"], "": [5, 6], "n\u00e4me \u2603": [7, 8]})


def odd(source: str) -> list[object]:
    return ODD.select(compile_expression(source, ODD.columns).alias("x")).to_series().to_list()


class EscapeTests(unittest.TestCase):
    def test_field_escape(self) -> None:
        self.assertEqual(odd("[a]]b] + 1"), [2, 3])
        self.assertEqual(odd("[]]]]]"), [3, 4])
        self.assertEqual(odd("[it's]"), ["x", "y"])
        self.assertEqual(tokenize("[a]]b]")[0].text, "a]b")

    def test_text_escape(self) -> None:
        self.assertEqual(evaluate("'it''s'"), ["it's"] )
        self.assertEqual(evaluate('"say ""hi"""'), ['say "hi"'] )
        self.assertEqual(evaluate("''"), [""] )
        self.assertEqual(evaluate("''''"), ["'"] )
        self.assertEqual(evaluate("'a\"b'"), ['a"b'] )
        self.assertEqual(evaluate("'[x]]'"), ["[x]]"] )

    def test_helpers_round_trip(self) -> None:
        for name in ODD.columns:
            self.assertEqual(odd(field_reference(name)), ODD[name].to_list())
        for value in ("a]b", "]]", "it's", "", "'", "''", '"q"', "n\u00e4me \u2603", "[x]"):
            self.assertEqual(evaluate(text_literal(value)), [value] )
        self.assertEqual(field_reference("a]b"), "[a]]b]")
        self.assertEqual(text_literal("it's"), "'it''s'")

    def test_unterminated(self) -> None:
        self.assertEqual(failure("[a]]"), "formula_unterminated_field")
        self.assertEqual(failure("'it''s"), "formula_unterminated_string")
        self.assertEqual(failure("'abc"), "formula_unterminated_string")

    def test_row_reference_with_escaped_name(self) -> None:
        resolve = row_resolver(ODD.columns, [])
        shifted = compile_expression("[Row-1:a]]b] + [a]]b]", ODD.columns, resolve)
        self.assertEqual(ODD.select(shifted.alias("x")).to_series().to_list(), [None, 3])
        ahead = compile_expression(field_reference("Row+1:a]b"), ODD.columns, resolve)
        self.assertEqual(ODD.select(ahead.alias("x")).to_series().to_list(), [2, None])
        with self.assertRaises(EngineError) as caught:
            compile_expression("[Row-1:a]]]", ODD.columns, resolve)
        self.assertEqual(caught.exception.code, "formula_unknown_field")


class ErrorTests(unittest.TestCase):
    def test_codes(self) -> None:
        self.assertEqual(failure("[missing]"), "formula_unknown_field")
        self.assertEqual(failure("Nope(1)"), "formula_unknown_function")
        self.assertEqual(failure("Left([s])"), "formula_argument_count")
        self.assertEqual(failure("'open"), "formula_unterminated_string")
        self.assertEqual(failure("[open"), "formula_unterminated_field")
        self.assertEqual(failure("1 +"), "formula_unexpected_end")
        self.assertEqual(failure("1 2"), "formula_unexpected")
        self.assertEqual(failure(""), "formula_empty")
        self.assertEqual(failure("word"), "formula_unknown_name")
        self.assertEqual(failure("Round([b], [a])"), "formula_literal_required")
        self.assertEqual(failure("DateAdd([d], 1, 'fortnights')"), "formula_unknown_unit")
        self.assertEqual(failure("1 $ 2"), "formula_unexpected_character")


if __name__ == "__main__":
    unittest.main()
