# docs/tests.md
import os
import shutil
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import polars as pl
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, QSettings, Qt, QThreadPool
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QLineEdit, QMenu, QPushButton, QTabBar, QWidget

from workflow.engine.workflow import Connection
from workflow.formula.compiler import compile_expression
from workflow.formula.lexer import text_literal
from workflow.tools import REGISTRY
from workflow.ui.canvas import NodeItem, PortItem
from workflow.ui.column_menu import (
    ColumnMenu,
    DuplicatesRequest,
    ExpandRequest,
    ExplodeRequest,
    FillRequest,
    FilterRequest,
    FormulaRequest,
    GroupRequest,
    ParseJsonRequest,
    RemoveRequest,
    RenameRequest,
    ReplaceRequest,
    SortRequest,
    SplitRequest,
    TypeRequest,
    UnpivotRequest,
    list_condition,
)
from workflow.ui.conditions_editor import ConditionsEditor
from workflow.ui.expand_menu import ExpandMenu
from workflow.ui.expression_editor import ExpressionEditor
from workflow.ui.frame_model import JSON_LIMIT, FrameModel, Nested
from workflow.ui.main_window import (
    COPY_STEP,
    DATA_DOCK,
    FILL_DOWN_STEP,
    FILTER_STEP,
    KEEP_DUPLICATES_STEP,
    MESSAGES_DOCK,
    PARSE_STEP,
    RENAME_STEP,
    TRANSFORM_STEP,
    MainWindow,
)
from workflow.ui.results import DEFAULT_COLUMN_WIDTH, MAX_COLUMN_WIDTH
from workflow.ui.popup import place_popup, screen_area
from workflow.ui.table_editor import TableEditor
from workflow.ui.theme import THEME_NAMES, load_theme
from workflow.ui.transforms import TRANSFORMS, Ask, expression

NESTED_CSV = 'id,raw,items,day\n1,"{""a"":1,""b"":""x""}","[1,2]",2024-03-05\n2,"{""a"":2,""b"":""y""}","[3]",2024-04-10'
EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "sales_by_region.flow"
SHORT_SCREEN = 480
SETTINGS_ROOT = Path(tempfile.gettempdir())

APP = QApplication.instance() or QApplication([])


def settle() -> None:
    for _ in range(4):
        QThreadPool.globalInstance().waitForDone(30_000)
        APP.processEvents()


def node_id_of(window: MainWindow, tool: str) -> str:
    return next(node_id for node_id, node in window.scene.workflow.nodes.items() if node.tool == tool)


def current_tab(window: QWidget) -> str:
    bar = next(bar for bar in window.findChildren(QTabBar) if bar.isVisible() and bar.count() == 2 and bar.tabText(0) in ("Data", "Messages"))
    return bar.tabText(bar.currentIndex())


class WindowSpy(QObject):
    def __init__(self, main: QWidget) -> None:
        super().__init__()
        self.main = main
        self.shown: list[str] = []

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget) and watched.isWindow() and watched is not self.main:
            self.shown.append(type(watched).__name__)
        return False


class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings_path = Path(tempfile.mkdtemp(dir=SETTINGS_ROOT, prefix="workflow-ui-")) / "settings.ini"
        self.window = MainWindow(EXAMPLE, QSettings(str(self.settings_path), QSettings.Format.IniFormat))
        self.window.resize(1400, 900)
        self.window.show()
        settle()

    def tearDown(self) -> None:
        settle()
        self.window.dirty = False
        self.window.close()
        shutil.rmtree(self.settings_path.parent, ignore_errors=True)

    def test_loads_example(self) -> None:
        self.assertEqual(len(self.window.scene.nodes), len(self.window.scene.workflow.nodes))
        self.assertEqual(len(self.window.scene.wires), len(self.window.scene.workflow.connections))
        self.assertFalse(self.window.dirty)

    def test_every_tool_configures_in_both_themes(self) -> None:
        scene = self.window.scene
        for key in REGISTRY:
            scene.add_node(key, QPointF(0.0, 600.0))
        for name in THEME_NAMES:
            self.window.apply_theme(name)
            self.assertEqual(APP.styleSheet(), load_theme(name).stylesheet)
            for node_id in list(scene.nodes):
                scene.select_node(node_id)
                self.assertEqual(self.window.selected, node_id)
                self.window.grab()
        settle()

    def test_selecting_opens_no_stray_windows(self) -> None:
        spy = WindowSpy(self.window)
        APP.installEventFilter(spy)
        try:
            for node_id in list(self.window.scene.nodes):
                self.window.scene.select_node(node_id)
                settle()
        finally:
            APP.removeEventFilter(spy)
        self.assertEqual(spy.shown, [])

    def test_selecting_shows_live_preview_without_running(self) -> None:
        self.window.scene.select_node("n3")
        settle()
        self.assertIsNone(self.window.result)
        self.assertEqual(self.window.results.model.rowCount(), 500)
        self.assertIn("Preview", self.window.state_label.text())
        self.assertEqual(self.window.results.ports.count(), 2)

    def test_editing_refreshes_preview_and_clears_run(self) -> None:
        self.window.run_workflow()
        settle()
        self.assertEqual(self.window.scene.nodes["n3"].status, "1,616 / 384 rows")
        self.window.scene.select_node("n9")
        settle()
        self.assertIn("full run", self.window.state_label.text())
        node = self.window.scene.workflow.nodes["n3"]
        node.config["conditions"][0]["value"] = "returned"
        self.window.on_config_changed()
        self.assertIsNone(self.window.result)
        self.window.preview_timer.timeout.emit()
        settle()
        self.assertIn("Preview", self.window.state_label.text())
        self.assertEqual(self.window.scene.nodes["n3"].status, "")

    def test_run_errors_mark_nodes(self) -> None:
        self.window.scene.workflow.nodes["n3"].config["conditions"][0]["field"] = "ghost"
        self.window.run_workflow()
        settle()
        self.assertTrue(self.window.scene.nodes["n3"].error)
        self.assertEqual(current_tab(self.window), "Messages")
        self.assertGreater(self.window.messages.topLevelItemCount(), 0)

    def test_header_filter_inserts_step(self) -> None:
        window = self.window
        before = set(window.scene.workflow.nodes)
        request = FilterRequest((list_condition("product", ["Gizmo"], ["Widget", "Gadget"]),))
        window.apply_column_action("n4", "out", request)
        settle()
        added = (set(window.scene.workflow.nodes) - before).pop()
        node = window.scene.workflow.nodes[added]
        self.assertEqual((node.tool, node.note), ("filter", FILTER_STEP))
        self.assertEqual(node.config["conditions"][0]["operator"], "one_of")
        self.assertIn(Connection("n4", "out", added, "in"), window.scene.workflow.connections)
        self.assertIn(Connection(added, "true", "n6", "left"), window.scene.workflow.connections)
        self.assertEqual(window.selected, added)
        self.assertEqual(set(window.results.model.frame["product"].unique()), {"Gizmo"})

    def test_header_filter_merges_into_selected_filter(self) -> None:
        window = self.window
        count = len(window.scene.workflow.nodes)
        row = {"join": "And", "field": "quantity", "operator": "greater", "value": "30", "value2": "", "values": []}
        window.apply_column_action("n3", "true", FilterRequest((row,)))
        settle()
        self.assertEqual(len(window.scene.workflow.nodes), count)
        self.assertEqual(len(window.scene.workflow.nodes["n3"].config["conditions"]), 2)
        self.assertTrue(all(value > 30 for value in window.results.model.frame["quantity"].to_list()))

    def test_header_sort_inserts_then_merges(self) -> None:
        window = self.window
        window.apply_column_action("n1", "out", SortRequest("quantity", True))
        settle()
        sort_id = window.selected
        self.assertEqual(window.scene.workflow.nodes[sort_id].tool, "sort")
        window.apply_column_action(sort_id, "out", SortRequest("order_id", False))
        settle()
        self.assertEqual([row["field"] for row in window.scene.workflow.nodes[sort_id].config["fields"]], ["quantity", "order_id"])
        quantities = window.results.model.frame["quantity"].to_list()
        self.assertEqual(quantities, sorted(quantities, reverse=True))

    def test_conditions_editor_edits_rows(self) -> None:
        self.window.scene.select_node("n3")
        settle()
        editors = self.window.config.findChildren(ConditionsEditor)
        self.assertEqual(len(editors), 1)
        editor = editors[0]
        editor.add()
        self.assertEqual(len(self.window.scene.workflow.nodes["n3"].config["conditions"]), 2)
        values, truncated = self.window.input_values("n3", "in", "status")
        self.assertEqual((sorted(values), truncated), (["cancelled", "returned", "shipped"], False))

    def test_wire_drag_and_delete(self) -> None:
        scene = self.window.scene
        scene.add_node("text_input", QPointF(0.0, 400.0))
        source = scene.nodes[max(scene.nodes, key=lambda key: int(key[1:]))]
        scene.add_node("sort", QPointF(300.0, 400.0))
        target = scene.nodes[max(scene.nodes, key=lambda key: int(key[1:]))]
        scene.begin_wire(source.outputs["out"])
        scene.drag_wire(QPointF(150.0, 400.0))
        scene.end_wire(target.inputs["in"].anchor() + QPointF(3.0, 0.0))
        expected = Connection(source.node.id, "out", target.node.id, "in")
        self.assertIn(expected, scene.workflow.connections)
        self.assertTrue(self.window.dirty)
        scene.clearSelection()
        source.setSelected(True)
        scene.delete_selected()
        self.assertNotIn(source.node.id, scene.workflow.nodes)
        self.assertNotIn(expected, scene.workflow.connections)
        self.assertFalse(any(isinstance(item, PortItem) and item.owner is source for item in scene.items()))

    def test_undo_and_redo(self) -> None:
        window = self.window
        scene = window.scene
        count = len(scene.workflow.nodes)
        self.assertFalse(window.undo_action.isEnabled())
        scene.add_node("sort", QPointF(0.0, 500.0))
        self.assertTrue(window.undo_action.isEnabled())
        window.undo()
        self.assertEqual(len(scene.workflow.nodes), count)
        self.assertFalse(window.dirty)
        window.redo()
        self.assertEqual(len(scene.workflow.nodes), count + 1)
        self.assertTrue(window.dirty)
        scene.select_node("n3")
        settle()
        scene.workflow.nodes["n3"].config["conditions"][0]["value"] = "returned"
        window.on_config_changed()
        window.undo()
        self.assertEqual(scene.workflow.nodes["n3"].config["conditions"][0]["value"], "shipped")
        self.assertEqual(window.selected, "n3")
        self.assertEqual(len(scene.workflow.nodes), count + 1)
        window.undo()
        self.assertEqual(len(scene.workflow.nodes), count)
        self.assertFalse(window.undo_action.isEnabled())

    def test_copy_cut_and_paste(self) -> None:
        window = self.window
        scene = window.scene
        count = len(scene.workflow.nodes)
        wires = len(scene.workflow.connections)
        scene.clearSelection()
        scene.nodes["n8"].setSelected(True)
        scene.nodes["n9"].setSelected(True)
        self.assertTrue(window.copy_selected())
        window.paste(QPointF(0.0, 800.0))
        self.assertEqual(len(scene.workflow.nodes), count + 2)
        self.assertEqual(len(scene.workflow.connections), wires + 1)
        pasted = scene.selected_ids()
        self.assertEqual(min(scene.workflow.nodes[node_id].y for node_id in pasted), 800.0)
        window.cut_selected()
        self.assertEqual(len(scene.workflow.nodes), count)
        window.paste(QPointF(0.0, 900.0))
        self.assertEqual(len(scene.workflow.nodes), count + 2)
        QApplication.clipboard().setText("not tools")
        window.paste(QPointF(0.0, 0.0))
        self.assertEqual(len(scene.workflow.nodes), count + 2)

    def test_run_to_here_and_reuse(self) -> None:
        window = self.window
        window.scene.select_node("n3")
        settle()
        window.run_to_selected()
        settle()
        self.assertEqual(set(window.result.frames), {"n1", "n2", "n3"})
        self.assertIn("full run", window.state_label.text())
        window.run_workflow()
        settle()
        self.assertTrue({"n1", "n2", "n3"} <= window.result.reused)
        self.assertTrue(window.scene.nodes["n3"].status.endswith("reused"))
        window.clear_cache()
        window.run_workflow()
        settle()
        self.assertEqual(window.result.reused, set())

    def test_column_menu_stays_on_screen(self) -> None:
        area = screen_area(QPoint(0, 0))
        values = list(range(40))
        bottom = QPoint(area.right() - 20, area.bottom() - 4)
        for anchor in (bottom, QPoint(area.left(), area.top() + 40)):
            menu = ColumnMenu(self.window, self.window.theme, "n", pl.Int64, values, False)
            place_popup(menu, anchor, 30)
            self.assertTrue(area.contains(menu.geometry()), menu.geometry())
            menu.deleteLater()
        menu = ColumnMenu(self.window, self.window.theme, "n", pl.Int64, values, False)
        place_popup(menu, bottom, 30)
        self.assertEqual(menu.geometry().bottom(), bottom.y() - 30 - 1)

    def empty_spot(self) -> QPoint:
        view = self.window.view
        spot = QPoint(12, view.viewport().height() - 12)
        self.assertIsNone(view.itemAt(spot))
        return spot

    def test_left_drag_on_empty_canvas_pans(self) -> None:
        view = self.window.view
        viewport = view.viewport()
        self.window.scene.select_node("n3")
        spot = self.empty_spot()
        before = (view.horizontalScrollBar().value(), view.verticalScrollBar().value())
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
        QTest.mouseMove(viewport, spot + QPoint(80, 40))
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot + QPoint(80, 40))
        after = (view.horizontalScrollBar().value(), view.verticalScrollBar().value())
        self.assertEqual((before[0] - after[0], before[1] - after[1]), (80, 40))
        self.assertEqual(self.window.scene.selected_ids(), {"n3"})
        QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.empty_spot())
        self.assertEqual(self.window.scene.selected_ids(), set())

    def test_ctrl_drag_selects_with_a_box(self) -> None:
        view = self.window.view
        viewport = view.viewport()
        card = self.window.scene.nodes["n1"]
        corner = view.mapFromScene(card.sceneBoundingRect().topLeft() - QPointF(20.0, 20.0))
        far = view.mapFromScene(card.sceneBoundingRect().bottomRight() + QPointF(10.0, 10.0))
        self.assertIsNone(view.itemAt(corner))
        QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, corner)
        QTest.mouseMove(viewport, far)
        QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, far)
        self.assertIn("n1", self.window.scene.selected_ids())
        self.assertEqual(view.dragMode(), view.DragMode.NoDrag)

    def test_panels_close_reopen_and_reset(self) -> None:
        window = self.window
        data = window.docks[DATA_DOCK]
        self.assertTrue(data.features() & data.DockWidgetFeature.DockWidgetMovable)
        data.close()
        self.assertFalse(data.isVisible())
        data.toggleViewAction().trigger()
        self.assertTrue(data.isVisible())
        window.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, data)
        self.assertEqual(window.dockWidgetArea(data), Qt.DockWidgetArea.TopDockWidgetArea)
        window.reset_layout()
        self.assertEqual(window.dockWidgetArea(data), Qt.DockWidgetArea.BottomDockWidgetArea)
        window.addDockWidget(Qt.DockWidgetArea.TopDockWidgetArea, data)
        window.close()
        reopened = MainWindow(EXAMPLE, QSettings(str(self.settings_path), QSettings.Format.IniFormat))
        self.assertEqual(reopened.dockWidgetArea(reopened.docks[DATA_DOCK]), Qt.DockWidgetArea.TopDockWidgetArea)
        reopened.reset_layout()
        reopened.close()

    def test_header_select_steps_insert_then_merge(self) -> None:
        window = self.window
        window.apply_column_action("n1", "out", RenameRequest("quantity", "qty"))
        settle()
        step = window.selected
        node = window.scene.workflow.nodes[step]
        self.assertEqual((node.tool, node.note), ("select", RENAME_STEP))
        self.assertIn("qty", window.results.model.frame.columns)
        window.apply_column_action(step, "out", TypeRequest("qty", "Float64"))
        settle()
        self.assertEqual(window.selected, step)
        self.assertEqual(window.results.model.frame.schema["qty"], pl.Float64)
        window.apply_column_action(step, "out", RemoveRequest("status", False))
        settle()
        self.assertNotIn("status", window.results.model.frame.columns)
        self.assertEqual(len(node.config["fields"]), 2)
        window.apply_column_action(step, "out", RemoveRequest("qty", True))
        settle()
        self.assertEqual(window.results.model.frame.columns, ["qty"])

    def test_header_fill_inserts_then_merges(self) -> None:
        window = self.window
        window.apply_column_action("n1", "out", FillRequest("status", False))
        settle()
        step = window.selected
        node = window.scene.workflow.nodes[step]
        self.assertEqual((node.tool, node.note), ("fill", FILL_DOWN_STEP))
        window.apply_column_action(step, "out", FillRequest("product", False))
        settle()
        self.assertEqual((window.selected, node.config["fields"]), (step, ["status", "product"]))
        window.apply_column_action(step, "out", FillRequest("product", True))
        settle()
        self.assertNotEqual(window.selected, step)

    def test_header_double_click_renames_column(self) -> None:
        window = self.window
        window.scene.select_node("n1")
        settle()
        header = window.results.header
        name = window.results.model.name(0)
        spot = header.section_rect(0).center()
        QTest.mouseDClick(header.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
        editor = header.editor
        self.assertIsNotNone(editor)
        self.assertEqual(editor.text(), name)
        editor.setText("renamed")
        QTest.keyClick(editor, Qt.Key.Key_Return)
        settle()
        self.assertEqual(window.scene.workflow.nodes[window.selected].tool, "select")
        self.assertEqual(window.results.model.name(0), "renamed")
        header = window.results.header
        header.start_rename(0)
        editor = header.editor
        editor.setText("ignored")
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        settle()
        self.assertEqual(window.results.model.name(0), "renamed")

    def test_header_type_icon_opens_type_menu(self) -> None:
        window = self.window
        window.scene.select_node("n1")
        settle()
        header = window.results.header
        asked: list[int] = []
        header.type_requested.connect(lambda section, point: asked.append(section))
        QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, header.type_rect(header.section_rect(1)).center())
        self.assertEqual(asked, [1])
        settle()
        menus = [menu for menu in window.results.findChildren(QMenu) if menu.isVisible()]
        self.assertEqual(len(menus), 1)
        choice = next(action for action in menus[0].actions() if action.text() == "Text")
        choice.trigger()
        menus[0].close()
        settle()
        self.assertEqual(window.scene.workflow.nodes[window.selected].config["fields"][0]["type"], "String")

    def test_card_more_button_and_rename(self) -> None:
        window = self.window
        view = window.view
        scene = window.scene
        asked: list[str | None] = []
        scene.menu_requested.disconnect(window.show_canvas_menu)
        scene.menu_requested.connect(lambda node_id, screen, point: asked.append(node_id))
        card = scene.nodes["n3"]
        spot = view.mapFromScene(card.mapToScene(card.more_rect().center()))
        before = card.pos()
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
        self.assertEqual(asked, ["n3"])
        self.assertEqual((card.pos(), scene.selected_ids()), (before, {"n3"}))
        QTest.mouseDClick(view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, view.mapFromScene(card.sceneBoundingRect().center()))
        self.assertEqual(view.viewport().findChildren(QLineEdit), [])
        window.rename_selected()
        name = window.config.name
        self.assertIsNotNone(name)
        self.assertEqual(name.selectedText(), name.text())
        name.setText("Orders feed")
        self.assertEqual(scene.workflow.nodes["n3"].note, "Orders feed")

    def nested_source(self) -> str:
        window = self.window
        window.scene.add_node("text_input", QPointF(0.0, 700.0))
        source = window.selected
        window.scene.workflow.nodes[source].config["data"] = NESTED_CSV
        window.on_config_changed()
        window.preview_timer.timeout.emit()
        settle()
        return source

    def column(self, name: str) -> int:
        return [series.name for series in self.window.results.model.columns].index(name)

    def click_expand(self, name: str) -> None:
        header = self.window.results.header
        spot = header.expand_rect(header.section_rect(self.column(name))).center()
        QTest.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
        settle()

    def test_data_dock_has_only_the_grid(self) -> None:
        window = self.window
        data = window.docks[DATA_DOCK]
        window.scene.select_node("n3")
        settle()
        bar = data.titleBarWidget()
        self.assertEqual(data.windowTitle(), "Data")
        self.assertEqual(bar.findChildren(QLabel), [])
        self.assertTrue(bar.isAncestorOf(window.results.ports))
        self.assertTrue(window.results.ports.isVisibleTo(bar))
        self.assertEqual([label.text() for label in data.findChildren(QLabel) if label.isVisibleTo(data) and label.text()], [])
        self.assertEqual(window.results.findChildren(QTabBar), [])
        self.assertTrue(window.state_label.text().startswith("Preview"))
        self.assertIn("500 rows", window.state_label.text())
        window.scene.select_node("n1")
        settle()
        self.assertFalse(window.results.ports.isVisibleTo(bar))
        window.scene.clearSelection()
        settle()
        self.assertIs(window.results.pages.currentWidget(), window.results.notice)
        self.assertEqual(window.results.notice.alignment(), Qt.AlignmentFlag.AlignCenter)
        self.assertEqual(window.state_label.text(), "")
        self.assertEqual(window.docks[MESSAGES_DOCK].windowTitle(), "Messages")
        self.assertIn(window.docks[MESSAGES_DOCK], window.tabifiedDockWidgets(data))
        self.assertEqual(current_tab(window), "Data")

    def test_preview_error_is_centred_in_the_grid(self) -> None:
        window = self.window
        window.scene.workflow.nodes["n3"].config["conditions"][0]["field"] = "ghost"
        window.scene.select_node("n3")
        settle()
        self.assertIs(window.results.pages.currentWidget(), window.results.notice)
        self.assertEqual(window.results.notice.objectName(), "invalid")
        self.assertIn("ghost", window.results.notice.text())

    def test_nested_columns_show_json(self) -> None:
        theme = load_theme("light")
        model = FrameModel(theme)
        model.set_frame(pl.DataFrame({"s": [{"k": "x" * 500}, None], "l": [[1, 2], None], "t": ["plain", "[1]"], "j": ['{"a": 1}', " [2]"]}))
        self.assertEqual([model.expand_kind(i) for i in range(4)], [Nested.RECORD, Nested.LIST, None, Nested.JSON])
        shown = model.data(model.index(0, 0))
        self.assertEqual((len(shown), shown[-1]), (JSON_LIMIT + 1, "…"))
        self.assertEqual(model.data(model.index(0, 1)), "[1, 2]")
        self.assertEqual(model.data(model.index(1, 0)), "null")
        self.assertEqual(model.data(model.index(0, 2)), "plain")
        self.assertEqual(model.data(model.index(0, 3)), '{"a": 1}')
        self.assertEqual(model.data(model.index(0, 1), Qt.ItemDataRole.ToolTipRole), "[\n  1,\n  2\n]")
        self.assertIsNone(model.data(model.index(0, 2), Qt.ItemDataRole.ToolTipRole))
        self.assertEqual(model.data(model.index(0, 1), Qt.ItemDataRole.ForegroundRole), theme.color("text_muted"))
        self.assertIsNone(model.data(model.index(0, 2), Qt.ItemDataRole.ForegroundRole))
        self.assertEqual(model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DecorationRole).name(), theme.icon("type_record.svg", "icon_muted").name())

    def test_json_text_expand_icon_parses_then_expands_record(self) -> None:
        window = self.window
        source = self.nested_source()
        model = window.results.model
        self.assertEqual(model.expand_kind(self.column("raw")), Nested.JSON)
        self.assertIsNone(model.expand_kind(self.column("id")))
        seen: list[int] = []
        window.results.header.expand_requested.connect(lambda section, point: seen.append(section))
        self.click_expand("raw")
        self.assertEqual(seen, [self.column("raw")])
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.note, node.config["field"]), ("json_parse", PARSE_STEP, "raw"))
        self.assertEqual(model.expand_kind(self.column("raw")), Nested.RECORD)
        self.assertEqual(model.data(model.index(0, self.column("raw"))), '{"a": 1, "b": "x"}')
        self.click_expand("raw")
        menu = window.results.findChildren(ExpandMenu)[0]
        self.assertEqual(menu.keys.values, ["a", "b"])
        self.assertTrue(menu.prefix.isChecked())
        menu.keys.list.item(2).setCheckState(Qt.CheckState.Unchecked)
        menu.apply()
        settle()
        step = window.scene.workflow.nodes[window.selected]
        self.assertEqual(step.tool, "unnest")
        self.assertEqual((step.note, step.config["fields"], step.config["keys"], step.config["prefix"]), ("Expanded raw", ["raw"], "a", True))
        self.assertIn(Connection(source, "out", node_id_of(window, "json_parse"), "in"), window.scene.workflow.connections)
        self.assertIn("raw.a", model.frame.columns)
        self.assertNotIn("raw.b", model.frame.columns)

    def test_expand_menu_requests(self) -> None:
        menu = ExpandMenu(self.window, self.window.theme, "rec", pl.Struct({"a": pl.Int64, "b": pl.String}))
        seen: list[object] = []
        menu.chosen.connect(seen.append)
        menu.apply()
        menu.prefix.setChecked(False)
        menu.keys.list.item(0).setCheckState(Qt.CheckState.Unchecked)
        menu.apply()
        self.assertEqual(seen, [ExpandRequest("rec", (), True)])
        menu = ExpandMenu(self.window, self.window.theme, "rec", pl.Struct({"a": pl.Int64}))
        menu.chosen.connect(seen.append)
        menu.prefix.setChecked(False)
        menu.apply()
        self.assertEqual(seen[-1], ExpandRequest("rec", (), False))

    def test_list_expand_icon_menu(self) -> None:
        window = self.window
        self.nested_source()
        self.click_expand("items")
        parsed = window.selected
        self.assertEqual(window.scene.workflow.nodes[parsed].tool, "json_parse")
        self.assertEqual(window.results.model.expand_kind(self.column("items")), Nested.LIST)
        self.click_expand("items")
        menus = [menu for menu in window.results.findChildren(QMenu) if menu.isVisible()]
        self.assertEqual([action.text() for action in menus[0].actions()], ["Expand to new rows", "Extract values…", "Count items"])
        before = window.results.model.rowCount()
        next(action for action in menus[0].actions() if action.text() == "Expand to new rows").trigger()
        menus[0].close()
        settle()
        step = window.scene.workflow.nodes[window.selected]
        self.assertEqual((step.tool, step.note, step.config["fields"]), ("explode", "Expanded items to rows", ["items"]))
        self.assertEqual((before, window.results.model.rowCount()), (2, 3))
        window.scene.select_node(parsed)
        settle()
        self.click_expand("items")
        menus = [menu for menu in window.results.findChildren(QMenu) if menu.isVisible()]
        with patch("workflow.ui.expand_menu.ask_argument", return_value="'; '"):
            next(action for action in menus[0].actions() if action.text() == "Extract values…").trigger()
        menus[0].close()
        settle()
        step = window.scene.workflow.nodes[window.selected]
        self.assertEqual((step.tool, step.config["formulas"][0]["expression"]), ("formula", "ListJoin([items], '; ')"))
        self.assertEqual(window.results.model.frame["items"].to_list(), ["1; 2", "3"])

    def test_formula_requests_insert_then_merge(self) -> None:
        window = self.window
        window.apply_column_action("n1", "out", FormulaRequest("product", "Upper([product])"))
        settle()
        step = window.selected
        node = window.scene.workflow.nodes[step]
        self.assertEqual((node.tool, node.note), ("formula", TRANSFORM_STEP))
        self.assertEqual(node.config["formulas"], [{"field": "product", "type": "", "expression": "Upper([product])"}])
        self.assertTrue(all(value == value.upper() for value in window.results.model.frame["product"].to_list()))
        window.apply_column_action(step, "out", FormulaRequest("status", "Upper([status])"))
        settle()
        self.assertEqual((window.selected, len(node.config["formulas"])), (step, 2))
        self.assertEqual(set(window.results.model.frame["status"].unique()), {"SHIPPED", "RETURNED", "CANCELLED"})
        window.apply_column_action(step, "out", FormulaRequest("quantity", "[quantity]", "", "quantity - Copy"))
        settle()
        self.assertEqual(window.selected, step)
        self.assertEqual(window.results.model.frame["quantity - Copy"].to_list(), window.results.model.frame["quantity"].to_list())
        window.apply_column_action("n1", "out", FormulaRequest("quantity", "[quantity]", "", "quantity - Copy"))
        settle()
        self.assertEqual(window.scene.workflow.nodes[window.selected].note, COPY_STEP)

    def test_duplicates_requests_choose_the_port(self) -> None:
        window = self.window
        window.scene.select_node("n1")
        settle()
        window.apply_column_action("n1", "out", DuplicatesRequest("product", False))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.config["fields"]), ("unique", ["product"]))
        unique = window.results.model.rowCount()
        self.assertEqual(window.results.current_port(), "unique")
        window.apply_column_action("n1", "out", DuplicatesRequest("product", True))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual(node.note, KEEP_DUPLICATES_STEP)
        self.assertEqual(window.results.current_port(), "duplicates")
        self.assertGreater(window.results.model.rowCount(), unique)
        self.assertTrue(any(c.source == node.id and c.source_port == "duplicates" for c in window.scene.workflow.connections))

    def test_structure_requests_insert_configured_steps(self) -> None:
        window = self.window
        window.apply_column_action("n1", "out", ReplaceRequest("status"))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.config["fields"]), ("find_replace", ["status"]))
        window.apply_column_action("n1", "out", SplitRequest("sales_rep"))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.config["field"], node.config["delimiter"]), ("text_to_columns", "sales_rep", ","))
        self.assertIn("sales_rep_1", window.results.model.frame.columns)
        window.apply_column_action("n1", "out", GroupRequest("product"))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual(node.tool, "summarize")
        self.assertEqual(window.results.model.frame.columns, ["product", "Count"])
        self.assertGreater(sum(window.results.model.frame["Count"].to_list()), 0)
        window.apply_column_action("n1", "out", UnpivotRequest("order_id"))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.config["keys"]), ("transpose", ["order_id"]))
        self.assertEqual(window.results.model.frame.columns, ["order_id", "Name", "Value"])

    def test_explode_and_parse_requests_insert_steps(self) -> None:
        window = self.window
        self.nested_source()
        source = window.selected
        window.apply_column_action(source, "out", ParseJsonRequest("items"))
        settle()
        parsed = window.selected
        window.apply_column_action(parsed, "out", ExplodeRequest("items"))
        settle()
        self.assertEqual(window.results.model.rowCount(), 3)
        window.apply_column_action(parsed, "out", ExpandRequest("raw", (), False))
        settle()
        node = window.scene.workflow.nodes[window.selected]
        self.assertEqual((node.tool, node.config["keys"], node.config["prefix"]), ("unnest", "", False))

    def open_menu(self, dtype: pl.DataType, field: str = "price") -> tuple[ColumnMenu, dict[str, QPushButton], list[object]]:
        menu = ColumnMenu(self.window, self.window.theme, field, dtype, [], False)
        seen: list[object] = []
        menu.chosen.connect(seen.append)
        return menu, {button.text().strip(): button for button in menu.findChildren(QPushButton)}, seen

    def transform_labels(self, dtype: pl.DataType) -> list[str]:
        menu, buttons, seen = self.open_menu(dtype)
        return [action.text() for action in buttons["Transform"].menu().actions() if action.text()]

    def test_column_menu_offers_transforms_and_actions(self) -> None:
        menu, buttons, seen = self.open_menu(pl.Float64)
        self.assertIn("Replace values…", buttons)
        self.assertIn("Split by delimiter", buttons)
        self.assertEqual(self.transform_labels(pl.Float64), ["Round…", "Round up", "Round down", "Absolute value", "Square root"])
        with patch("workflow.ui.column_menu.ask_argument", return_value="2"):
            buttons["Transform"].menu().actions()[0].trigger()
        buttons["Transform"].menu().actions()[1].trigger()
        self.assertEqual(seen, [FormulaRequest("price", "Round([price], 2)"), FormulaRequest("price", "Ceil([price])")])
        menu, buttons, seen = self.open_menu(pl.Float64)
        buttons["Duplicate column"].click()
        more = {action.text(): action for action in buttons["More"].menu().actions() if action.text()}
        self.assertEqual(list(more), ["Remove duplicates", "Keep duplicates", "Group by", "Unpivot other columns"])
        for action in more.values():
            action.trigger()
        buttons["Replace values…"].click()
        buttons["Split by delimiter"].click()
        self.assertEqual(
            seen,
            [
                FormulaRequest("price", "[price]", "", "price - Copy"),
                DuplicatesRequest("price", False),
                DuplicatesRequest("price", True),
                GroupRequest("price"),
                UnpivotRequest("price"),
                ReplaceRequest("price"),
                SplitRequest("price"),
            ],
        )
        menu, buttons, seen = self.open_menu(pl.Float64)
        filters = buttons["Number filters"].menu().actions()
        self.assertEqual(filters[0].text(), "Remove empty")
        filters[0].trigger()
        self.assertEqual([row["operator"] for request in seen for row in request.conditions], ["is_not_null"])
        menu, buttons, seen = self.open_menu(pl.String)
        self.assertEqual(
            self.transform_labels(pl.String),
            ["lowercase", "UPPERCASE", "Capitalize each word", "Trim", "Clean", "Length", "Parse JSON"],
        )
        next(action for action in buttons["Transform"].menu().actions() if action.text() == "Parse JSON").trigger()
        self.assertEqual(seen, [ParseJsonRequest("price")])
        menu, buttons, seen = self.open_menu(pl.String)
        buttons["Text filters"].menu().actions()[0].trigger()
        self.assertEqual(seen[0].conditions[0]["operator"], "is_not_empty")
        self.assertIn("Day name", self.transform_labels(pl.Date))
        self.assertLessEqual(menu.height(), 700)

    def test_text_tools_are_offered_for_every_flat_type_only(self) -> None:
        flat = (pl.Int64, pl.Float64, pl.Boolean, pl.Date, pl.Datetime, pl.Time, pl.Duration, pl.String)
        for dtype in flat:
            menu, buttons, seen = self.open_menu(dtype)
            self.assertIn("Replace values…", buttons, dtype)
            self.assertIn("Split by delimiter", buttons, dtype)
        for dtype in (pl.Struct({"a": pl.Int64}), pl.List(pl.Int64), pl.Array(pl.Int64, 2), pl.Binary):
            menu, buttons, seen = self.open_menu(dtype)
            self.assertNotIn("Replace values…", buttons, dtype)
            self.assertNotIn("Split by delimiter", buttons, dtype)

    def test_transform_menus_by_type(self) -> None:
        self.assertEqual(self.transform_labels(pl.Boolean), ["Invert", "To text"])
        self.assertEqual(self.transform_labels(pl.Time), ["Hour", "Minute", "Second"])
        self.assertEqual(
            self.transform_labels(pl.Duration), ["Total days", "Total hours", "Total minutes", "Total seconds"]
        )
        dates = self.transform_labels(pl.Date)
        self.assertEqual(self.transform_labels(pl.Datetime), ["Date only", "Time only", "Hour", "Minute"] + dates)
        self.assertNotIn("Hour", dates)
        self.assertEqual(self.transform_labels(pl.Datetime("us", "UTC"))[:2], ["Date only", "Time only"])
        self.assertEqual(self.transform_labels(pl.Decimal(10, 2))[0], "Round…")

    def test_every_transform_runs_on_an_awkward_column_name(self) -> None:
        samples = {
            "Text": pl.Series(["Hello", None]),
            "Number": pl.Series([1.234, None]),
            "Date": pl.Series([date(2024, 3, 5), None]),
            "Date/Time": pl.Series([datetime(2024, 3, 5, 10, 30), None]),
            "Time": pl.Series([time(10, 30), None]),
            "Duration": pl.Series([timedelta(hours=30), None]),
            "True/False": pl.Series([True, None]),
            "Record": pl.Series([{"a": 1}, None]),
            "List": pl.Series([[1, 2], None]),
        }
        for name in ("a]b", "it's", "x]]y", "{arg}", "{field}"):
            for group, series in samples.items():
                frame = pl.DataFrame({name: series})
                for transform in TRANSFORMS[group]:
                    arg = {Ask.NONE: "", Ask.DIGITS: "1", Ask.SEPARATOR: text_literal(name)}[transform.ask]
                    source = expression(transform, name, arg)
                    result = frame.select(compile_expression(source, [name]).alias("out"))
                    self.assertEqual(result.height, 2, (name, group, transform.label, source))
        out = pl.DataFrame({"a]b": ["Hello"]}).select(compile_expression(expression(TRANSFORMS["Text"][1], "a]b"), ["a]b"]))
        self.assertEqual(out.to_series().to_list(), ["HELLO"])
        self.assertEqual(expression(TRANSFORMS["Text"][1], "{arg}", "x"), "Upper([{arg}])")

    def test_awkward_column_names_through_transform_duplicate_and_extract(self) -> None:
        window = self.window
        window.scene.add_node("text_input", QPointF(0.0, 700.0))
        source = window.selected
        window.scene.workflow.nodes[source].config["data"] = "a]b,it's\nHello,[1]\nworld,[2]"
        window.on_config_changed()
        window.preview_timer.timeout.emit()
        settle()
        self.assertEqual(window.results.model.frame.columns, ["a]b", "it's"])
        menu, buttons, seen = self.open_menu(pl.String, "a]b")
        self.assertTrue(buttons["Transform"].isEnabled() and buttons["Duplicate column"].isEnabled())
        buttons["Transform"].menu().actions()[1].trigger()
        buttons["Duplicate column"].click()
        for request in seen:
            window.apply_column_action(window.selected, "out", request)
            settle()
        frame = window.results.model.frame
        self.assertEqual(frame["a]b"].to_list(), ["HELLO", "WORLD"])
        self.assertEqual(frame["a]b - Copy"].to_list(), ["HELLO", "WORLD"])

    def test_extract_values_quotes_the_delimiter(self) -> None:
        window = self.window
        self.nested_source()
        self.click_expand("items")
        self.click_expand("items")
        menus = [menu for menu in window.results.findChildren(QMenu) if menu.isVisible()]
        with patch("workflow.ui.transforms.QInputDialog.getText", return_value=("it's", True)):
            next(action for action in menus[0].actions() if action.text() == "Extract values…").trigger()
        menus[0].close()
        settle()
        step = window.scene.workflow.nodes[window.selected]
        self.assertEqual(step.config["formulas"][0]["expression"], "ListJoin([items], 'it''s')")
        self.assertEqual(window.results.model.frame["items"].to_list(), ["1it's2", "3"])

    def test_expression_editor_inserts_awkward_field_names(self) -> None:
        editor = ExpressionEditor(["a]b", "plain"])
        editor.insert_field(1)
        self.assertEqual(editor.text.toPlainText(), "[a]]b]")
        self.assertEqual(editor.status.objectName(), "valid")

    def test_column_menu_fits_a_short_screen(self) -> None:
        for kind in (pl.String, pl.Datetime, pl.Struct({"a": pl.Int64})):
            menu = ColumnMenu(self.window, self.window.theme, "n", kind, list(range(80)), True)
            self.assertLessEqual(menu.minimumSizeHint().height(), SHORT_SCREEN - 80)
            self.assertGreater(menu.height(), SHORT_SCREEN)
            for height in (SHORT_SCREEN, 420):
                area = QRect(0, 0, 1200, height)
                with patch("workflow.ui.popup.screen_area", return_value=area):
                    place_popup(menu, QPoint(300, height - 40), 30)
                    self.assertTrue(area.contains(menu.geometry()), (height, menu.geometry()))
                    place_popup(menu, QPoint(300, 40), 30)
                    self.assertTrue(area.contains(menu.geometry()), (height, menu.geometry()))
            menu.show()
            settle()
            self.assertGreaterEqual(menu.actions_area.height(), 96)
            self.assertGreaterEqual(menu.values.list.height(), 96)
            menu.close()
        menu = ColumnMenu(self.window, self.window.theme, "n", pl.String, list(range(80)), True)
        menu.show()
        settle()
        bar = menu.actions_area.verticalScrollBar()
        self.assertFalse(bar.isVisible())
        menu.resize(menu.width(), 380)
        settle()
        self.assertTrue(bar.isVisible())
        bar.setValue(bar.maximum())
        self.assertGreater(bar.value(), 0)
        menu.close()

    def test_messages_bar_has_no_title_text(self) -> None:
        window = self.window
        messages = window.docks[MESSAGES_DOCK]
        self.assertEqual(messages.windowTitle(), "Messages")
        self.assertEqual(messages.titleBarWidget().findChildren(QLabel), [])
        self.assertEqual(window.docks[DATA_DOCK].titleBarWidget().findChildren(QLabel), [])
        self.assertEqual([dock.titleBarWidget().findChildren(QLabel) != [] for dock in window.docks], [True, True, False, False])
        self.assertEqual(messages.toggleViewAction().text(), "Messages")

    def test_properties_table_fits_and_shows_the_start_of_each_cell(self) -> None:
        window = self.window
        window.scene.select_node("n4")
        settle()
        table = window.config.findChildren(TableEditor)[0]
        header = table.table.horizontalHeader()
        sizes = [header.sectionSize(index) for index in range(header.count())]
        self.assertLessEqual(sum(sizes), table.table.viewport().width() + 1)
        self.assertFalse(table.table.horizontalScrollBar().isVisible())
        for row in range(table.table.rowCount()):
            for column in range(table.table.columnCount()):
                combo = table.table.cellWidget(row, column)
                if isinstance(combo, QComboBox) and combo.isEditable():
                    self.assertEqual(combo.lineEdit().cursorPosition(), 0)
        self.assertEqual(header.defaultAlignment() & Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignLeft)

    def test_data_headers_widen_to_fit_long_names(self) -> None:
        window = self.window
        window.results.show_frames("n1", REGISTRY["input"], {"out": pl.DataFrame({"short": [1], "a_rather_long_column_name_indeed": [2]})}, False, 10, None)
        header = window.results.header
        self.assertGreaterEqual(header.sectionSize(0), DEFAULT_COLUMN_WIDTH)
        self.assertGreater(header.sectionSize(1), header.sectionSize(0))
        self.assertLessEqual(header.sectionSize(1), MAX_COLUMN_WIDTH)

    def test_menu_actions_have_icons_and_run_stays_in_sync(self) -> None:
        window = self.window
        for action in (
            window.cut_action,
            window.copy_action,
            window.paste_action,
            window.duplicate_action,
            window.delete_action,
            window.select_all_action,
            window.fit_action,
            window.rename_action,
            window.run_menu_action,
        ):
            self.assertFalse(action.icon().isNull(), action.text())
        window.set_runnable(False)
        self.assertEqual((window.run_action.isEnabled(), window.run_menu_action.isEnabled()), (False, False))
        window.set_runnable(True)
        self.assertEqual((window.run_action.isEnabled(), window.run_menu_action.isEnabled()), (True, True))
        self.assertFalse(window.statusBar().isSizeGripEnabled())

    def test_duplicate_keeps_internal_wires(self) -> None:
        scene = self.window.scene
        before = len(scene.workflow.connections)
        scene.clearSelection()
        scene.nodes["n8"].setSelected(True)
        scene.nodes["n9"].setSelected(True)
        scene.duplicate_selected()
        self.assertEqual(len(scene.workflow.connections), before + 1)
        self.assertEqual(sum(isinstance(item, NodeItem) and item.isSelected() for item in scene.items()), 2)


if __name__ == "__main__":
    unittest.main()
