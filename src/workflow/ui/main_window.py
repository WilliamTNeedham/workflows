# docs/ui/main_window.md
import json
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, QMimeData, QPoint, QPointF, QSettings, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QCursor, QFont, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFrame,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from workflow.engine.cache import EMPTY, Cache
from workflow.engine.executor import Preview, RunResult, distinct_values, input_schemas
from workflow.engine.messages import EngineError, Level, Message
from workflow.engine.tool import Context, Tool
from workflow.engine.workflow import Workflow, is_fragment
from workflow.tools import CATEGORIES, REGISTRY, TOOLS
from workflow.tools.aggregates import GROUP_BY
from workflow.tools.explode import Explode
from workflow.tools.fill import DOWN, UP, Fill
from workflow.tools.filter import CONDITIONS, Filter
from workflow.tools.find_replace import FindReplace
from workflow.tools.formula import Formula
from workflow.tools.json_parse import NESTED, JsonParse
from workflow.tools.select import Select
from workflow.tools.summarize import Summarize
from workflow.tools.text_to_columns import TextToColumns
from workflow.tools.transpose import Transpose
from workflow.tools.unique import Unique
from workflow.tools.unnest import Unnest
from workflow.ui.canvas import CanvasScene, CanvasView
from workflow.ui.column_menu import (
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
)
from workflow.ui.config_panel import ConfigPanel
from workflow.ui.history import History, restore, snapshot
from workflow.ui.messages_panel import MessagesPanel
from workflow.ui.palette import ToolPalette
from workflow.ui.results import ResultsPanel
from workflow.ui.runner import PreviewJob, RunJob
from workflow.ui.theme import DEFAULT_THEME, THEME_NAMES, Theme, load_theme, ui_font

APP_NAME = "Workflow"
FILE_FILTER = "Workflows (*.flow);;All files (*)"
PREVIEW_DELAY_MS = 350
HISTORY_DELAY_MS = 400
CLIPBOARD_MIME = "application/x-workflow-fragment"
LAYOUT_KEY = "layout"
LAYOUT_VERSION = 2
PANEL_GUTTER = 6
CANVAS_INSET = 3
DOCK_INSET = 4
DOCK_FEATURES = (
    QDockWidget.DockWidgetFeature.DockWidgetMovable
    | QDockWidget.DockWidgetFeature.DockWidgetFloatable
    | QDockWidget.DockWidgetFeature.DockWidgetClosable
)
FILTER_STEP = "Filtered rows"
SORT_STEP = "Sorted rows"
RENAME_STEP = "Renamed columns"
TYPE_STEP = "Changed type"
REMOVE_STEP = "Removed columns"
KEEP_STEP = "Removed other columns"
FILL_DOWN_STEP = "Filled down"
FILL_UP_STEP = "Filled up"
TRANSFORM_STEP = "Transformed columns"
COPY_STEP = "Duplicated column"
REMOVE_DUPLICATES_STEP = "Removed duplicates"
KEEP_DUPLICATES_STEP = "Kept duplicates"
REPLACE_STEP = "Replaced values"
SPLIT_STEP = "Split column"
GROUP_STEP = "Grouped rows"
UNPIVOT_STEP = "Unpivoted other columns"
PARSE_STEP = "Parsed JSON"
EXPAND_PREFIX = "Expanded "
EXPAND_ROWS_SUFFIX = " to rows"
COUNT_ACTION = "Count"
COUNT_NAME = "Count"
COUNT_FALLBACK = "Rows"
DEFAULT_SEPARATOR = "."
NEWLINE = chr(10)
DATA_DOCK = 2
MESSAGES_DOCK = 3


def select_row(field: str) -> dict[str, object]:
    return {"field": field, "keep": True, "rename": "", "type": ""}


def output_name(row: dict[str, object]) -> str:
    return str(row.get("rename", "")).strip() or str(row.get("field", "")).strip()


def change_row(row: dict[str, object], request: RenameRequest | TypeRequest | RemoveRequest) -> None:
    match request:
        case RenameRequest(name=name):
            row["rename"] = "" if name == row["field"] else name
        case TypeRequest(type_name=name):
            row["type"] = name
        case RemoveRequest(others=others):
            row["keep"] = others


def select_step(request: RenameRequest | TypeRequest | RemoveRequest) -> str:
    match request:
        case RenameRequest():
            return RENAME_STEP
        case TypeRequest():
            return TYPE_STEP
        case RemoveRequest(others=True):
            return KEEP_STEP
    return REMOVE_STEP


class MainWindow(QMainWindow):
    def __init__(self, path: Path | None = None, settings: QSettings | None = None) -> None:
        super().__init__()
        self.settings = settings if settings is not None else QSettings(APP_NAME, "Designer")
        self.theme: Theme = load_theme(str(self.settings.value("theme", DEFAULT_THEME)))
        self.path: Path | None = None
        self.dirty = False
        self.result: RunResult | None = None
        self.job: RunJob | None = None
        self.previews: dict[int, PreviewJob] = {}
        self.ticket = 0
        self.selected: str | None = None
        self.cache: Cache = EMPTY
        self.history = History()
        self.saved = ""
        self.scene = CanvasScene(REGISTRY, self.theme)
        self.view = CanvasView(self.scene)
        self.setCentralWidget(self.card(self.view, "canvasCard", CANVAS_INSET, CANVAS_INSET))
        self.setContentsMargins(PANEL_GUTTER, 0, PANEL_GUTTER, PANEL_GUTTER)
        self.palette = ToolPalette(TOOLS, CATEGORIES)
        self.config = ConfigPanel(self.theme)
        self.results = ResultsPanel(self.theme, self.output_values)
        self.messages = MessagesPanel(self.theme)
        self.state_label = QLabel()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addPermanentWidget(self.state_label)
        self.results.state_changed.connect(self.state_label.setText)
        self.setDockNestingEnabled(True)
        self.dock_closers: list[QToolButton] = []
        self.docks = [
            self.dock("Tools", self.palette, Qt.DockWidgetArea.LeftDockWidgetArea),
            self.dock("Properties", self.config, Qt.DockWidgetArea.RightDockWidgetArea),
            self.dock("Data", self.results, Qt.DockWidgetArea.BottomDockWidgetArea, False, self.results.ports),
            self.dock("Messages", self.messages, Qt.DockWidgetArea.BottomDockWidgetArea, False),
        ]
        self.tabifyDockWidget(self.docks[DATA_DOCK], self.docks[MESSAGES_DOCK])
        self.docks[DATA_DOCK].raise_()
        self.setTabPosition(Qt.DockWidgetArea.AllDockWidgetAreas, QTabWidget.TabPosition.South)
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(PREVIEW_DELAY_MS)
        self.preview_timer.timeout.connect(self.refresh_data)
        self.history_timer = QTimer(self)
        self.history_timer.setSingleShot(True)
        self.history_timer.setInterval(HISTORY_DELAY_MS)
        self.history_timer.timeout.connect(self.commit_history)
        self.build_actions()
        self.scene.node_selected.connect(self.on_select)
        self.scene.edited.connect(self.on_edited)
        self.scene.notice.connect(self.show_notice)
        self.scene.menu_requested.connect(self.show_canvas_menu)
        self.config.changed.connect(self.on_config_changed)
        self.palette.tool_activated.connect(lambda key: self.scene.add_node(key, self.view.center_point()))
        self.messages.message_activated.connect(self.scene.select_node)
        self.results.column_action.connect(self.apply_column_action)
        self.apply_theme(self.theme.name)
        self.default_layout = self.saveState(LAYOUT_VERSION)
        saved_layout = self.settings.value(LAYOUT_KEY)
        if isinstance(saved_layout, QByteArray):
            self.restoreState(saved_layout, LAYOUT_VERSION)
        if path is not None:
            self.open_path(path)
        else:
            self.new_workflow()

    def dock(
        self, title: str, widget: QWidget, area: Qt.DockWidgetArea, titled: bool = True, extra: QWidget | None = None
    ) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(title)
        dock.setWidget(self.card(widget, "dockBody", DOCK_INSET, 0))
        dock.setFeatures(DOCK_FEATURES)
        bar = QWidget()
        bar.setObjectName("dockTitle")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar.setToolTip("Drag to move this panel; double-click to float it")
        closer = QToolButton()
        closer.setObjectName("dockClose")
        closer.setIconSize(QSize(12, 12))
        closer.setToolTip("Close panel (View → Panels brings it back)")
        closer.clicked.connect(dock.close)
        self.dock_closers.append(closer)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 9 if titled else 6, 8, 5 if titled else 4)
        if titled:
            heading = QLabel(title)
            heading.setFont(ui_font(9.0, QFont.Weight.DemiBold))
            row.addWidget(heading)
        row.addStretch(1)
        if extra is not None:
            row.addWidget(extra)
        row.addWidget(closer)
        dock.setTitleBarWidget(bar)
        self.addDockWidget(area, dock)
        return dock

    def card(self, widget: QWidget, name: str, inset: int, top: int) -> QFrame:
        frame = QFrame()
        frame.setObjectName(name)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(inset, top, inset, inset)
        layout.addWidget(widget)
        return frame

    def reset_layout(self) -> None:
        self.restoreState(self.default_layout, LAYOUT_VERSION)
        for dock in self.docks:
            dock.setFloating(False)
            dock.show()

    def build_actions(self) -> None:
        toolbar = QToolBar("Main")
        toolbar.setObjectName("main")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(16, 16))
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(toolbar)
        self.icon_actions: list[tuple[QAction, str, str]] = []
        menu = self.menuBar().addMenu("&File")
        for text, icon, shortcut, slot in (
            ("New", "new.svg", QKeySequence.StandardKey.New, self.on_new),
            ("Open…", "open.svg", QKeySequence.StandardKey.Open, self.on_open),
            ("Save", "save.svg", QKeySequence.StandardKey.Save, self.save),
        ):
            action = self.action(text, [QKeySequence(shortcut)], slot, icon)
            menu.addAction(action)
            toolbar.addAction(action)
        menu.addAction(self.action("Save As…", [QKeySequence(QKeySequence.StandardKey.SaveAs)], self.save_as, "save.svg"))
        menu.addSeparator()
        menu.addAction(self.action("Exit", [QKeySequence(QKeySequence.StandardKey.Quit)], self.close, "dismiss.svg"))
        edit = self.menuBar().addMenu("&Edit")
        self.undo_action = self.action("Undo", [QKeySequence(QKeySequence.StandardKey.Undo)], self.undo, "undo.svg")
        self.redo_action = self.action("Redo", [QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")], self.redo, "redo.svg")
        edit.addAction(self.undo_action)
        edit.addAction(self.redo_action)
        edit.addSeparator()
        self.cut_action = self.canvas_action("Cut", QKeySequence.StandardKey.Cut, self.cut_selected, "cut.svg")
        self.copy_action = self.canvas_action("Copy", QKeySequence.StandardKey.Copy, self.copy_selected, "copy.svg")
        self.paste_action = self.canvas_action("Paste", QKeySequence.StandardKey.Paste, self.paste, "paste.svg")
        self.duplicate_action = self.canvas_action("Duplicate", QKeySequence("Ctrl+D"), self.scene.duplicate_selected, "duplicate.svg")
        self.delete_action = self.canvas_action("Delete", QKeySequence.StandardKey.Delete, self.scene.delete_selected, "delete.svg")
        self.select_all_action = self.canvas_action("Select all", QKeySequence.StandardKey.SelectAll, self.scene.select_all, "select_all.svg")
        self.fit_action = self.canvas_action("Zoom to fit", QKeySequence("Ctrl+0"), self.view.fit, "fit.svg")
        self.rename_action = self.canvas_action("Rename…", QKeySequence("F2"), self.rename_selected, "rename.svg")
        for action in (self.cut_action, self.copy_action, self.paste_action, self.duplicate_action, self.delete_action):
            edit.addAction(action)
        edit.addAction(self.rename_action)
        edit.addAction(self.select_all_action)
        edit.addSeparator()
        edit.addAction(self.fit_action)
        view = self.menuBar().addMenu("&View")
        themes = QActionGroup(self)
        self.theme_actions: dict[str, QAction] = {}
        for name in THEME_NAMES:
            action = QAction(load_theme(name).label + " theme", self)
            action.setCheckable(True)
            action.triggered.connect(lambda checked=False, name=name: self.apply_theme(name))
            themes.addAction(action)
            view.addAction(action)
            self.theme_actions[name] = action
        view.addSeparator()
        panels = view.addMenu("Panels")
        for dock in self.docks:
            panels.addAction(dock.toggleViewAction())
        view.addAction(self.action("Reset layout", [], self.reset_layout))
        toolbar.addSeparator()
        toolbar.addAction(self.undo_action)
        toolbar.addAction(self.redo_action)
        toolbar.addSeparator()
        self.run_action = self.action("Run", [], self.run_workflow, "run.svg", "accent_fg")
        self.run_menu_action = self.action("Run", [QKeySequence("F5"), QKeySequence("Ctrl+R")], self.run_workflow, "run.svg", "accent")
        self.run_action.setToolTip("Run the whole workflow (F5)")
        self.run_to_action = self.action("Run to here", [QKeySequence("Shift+F5")], self.run_to_selected, "run_to.svg")
        self.run_to_action.setToolTip("Run the selected tool and everything before it (Shift+F5)")
        clear = self.action("Clear cached results", [], self.clear_cache, "delete.svg")
        toolbar.addAction(self.run_action)
        toolbar.widgetForAction(self.run_action).setObjectName("run")
        toolbar.addAction(self.run_to_action)
        workflow_menu = self.menuBar().addMenu("&Workflow")
        workflow_menu.addAction(self.run_menu_action)
        workflow_menu.addAction(self.run_to_action)
        workflow_menu.addSeparator()
        workflow_menu.addAction(clear)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(spacer)
        self.toggle_action = self.action("Theme", [], self.toggle_theme, "theme.svg")
        self.toggle_action.setToolTip("Switch between light and dark")
        toolbar.addAction(self.toggle_action)
        self.update_actions()

    def action(
        self, text: str, shortcuts: list[QKeySequence], slot: Callable[[], object], icon: str = "", tone: str = "icon"
    ) -> QAction:
        action = QAction(text, self)
        action.setShortcuts(shortcuts)
        action.triggered.connect(lambda checked=False: slot())
        if icon:
            self.icon_actions.append((action, icon, tone))
        return action

    def canvas_action(
        self, text: str, shortcut: QKeySequence | QKeySequence.StandardKey, slot: Callable[[], object], icon: str
    ) -> QAction:
        action = self.action(text, [QKeySequence(shortcut)], slot, icon)
        action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.view.addAction(action)
        return action

    def update_actions(self) -> None:
        self.undo_action.setEnabled(self.history.can_undo() or self.history_timer.isActive())
        self.redo_action.setEnabled(self.history.can_redo())
        self.run_to_action.setEnabled(self.selected is not None and self.job is None)

    def apply_theme(self, name: str) -> None:
        self.theme = load_theme(name)
        self.settings.setValue("theme", self.theme.name)
        app = QApplication.instance()
        app.setPalette(self.theme.palette())
        app.setStyleSheet(self.theme.stylesheet)
        for action, icon, tone in self.icon_actions:
            action.setIcon(self.theme.icon(icon, tone))
        for closer in self.dock_closers:
            closer.setIcon(self.theme.icon("dismiss.svg", "icon_muted"))
        self.theme_actions[self.theme.name].setChecked(True)
        self.scene.set_theme(self.theme)
        self.view.viewport().update()
        self.palette.set_theme(self.theme)
        self.results.set_theme(self.theme)
        self.messages.set_theme(self.theme)
        self.config.set_theme(self.theme)

    def toggle_theme(self) -> None:
        names = list(THEME_NAMES)
        self.apply_theme(names[(names.index(self.theme.name) + 1) % len(names)])

    def context(self) -> Context:
        return Context(self.path.parent if self.path is not None else Path.cwd())

    def labels(self) -> dict[str, str]:
        found: dict[str, str] = {}
        for node_id, node in self.scene.workflow.nodes.items():
            tool = REGISTRY.get(node.tool)
            found[node_id] = node.note or (tool.label if tool is not None else node.tool)
        return found

    def tool_of(self, node_id: str | None) -> type[Tool] | None:
        node = self.scene.workflow.nodes.get(node_id) if node_id else None
        return REGISTRY.get(node.tool) if node is not None else None

    def output_values(self, node_id: str, port: str, field: str) -> tuple[list[object], bool]:
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            return distinct_values(self.scene.workflow, REGISTRY, self.context(), node_id, port, field, cache=self.cache)
        except Exception:
            return [], False
        finally:
            QGuiApplication.restoreOverrideCursor()

    def input_values(self, node_id: str, port: str, field: str) -> tuple[list[object], bool]:
        source = next((c for c in self.scene.workflow.incoming(node_id) if c.target_port == port), None)
        if source is None:
            return [], False
        return self.output_values(source.source, source.source_port, field)

    def on_select(self, node_id: str | None) -> None:
        self.selected = node_id
        workflow = self.scene.workflow
        node = workflow.nodes.get(node_id) if node_id else None
        tool = self.tool_of(node_id)
        schemas = input_schemas(workflow, REGISTRY, self.context(), node_id, self.cache) if tool is not None else {}
        self.config.show_node(
            node,
            tool,
            schemas,
            self.context().base_dir,
            lambda port, field: self.input_values(node_id, port, field),
        )
        self.preview_timer.stop()
        self.update_actions()
        self.refresh_data()

    def on_config_changed(self) -> None:
        if self.selected is not None:
            self.scene.refresh_node(self.selected)
        self.on_edited(True)

    def on_edited(self, structural: bool) -> None:
        self.mark_dirty()
        self.history_timer.start()
        self.update_actions()
        if not structural:
            return
        if self.result is not None:
            self.result = None
            self.scene.show_results(None)
        if self.selected is not None:
            self.preview_timer.start()

    def refresh_data(self) -> None:
        node_id = self.selected
        tool = self.tool_of(node_id)
        if node_id is None or tool is None:
            self.results.show_empty("Select a tool to preview its data.")
            return
        if self.result is not None and self.result.frames.get(node_id):
            self.results.show_frames(node_id, tool, self.result.frames[node_id], True, 0, None)
            return
        self.ticket += 1
        self.results.show_loading(node_id, tool)
        job = PreviewJob(self.ticket, self.scene.workflow.copy(), self.context(), node_id, self.cache)
        job.signals.finished.connect(self.on_preview)
        self.previews[self.ticket] = job
        QThreadPool.globalInstance().start(job)

    def on_preview(self, ticket: int, preview: Preview) -> None:
        self.previews.pop(ticket, None)
        if ticket != self.ticket or preview.node != self.selected:
            return
        tool = self.tool_of(preview.node)
        if tool is None:
            return
        self.results.show_frames(preview.node, tool, preview.frames, False, preview.limit, preview.error())

    def apply_column_action(self, node_id: str, port: str, request: object) -> None:
        node = self.scene.workflow.nodes.get(node_id)
        if node is None:
            return
        if isinstance(request, FilterRequest):
            rows = list(request.conditions)
            mergeable = (
                node.tool == Filter.key
                and port == "true"
                and Filter.configure(node.config)["mode"] == CONDITIONS
                and not request.has_or()
            )
            if mergeable:
                existing = [row for row in node.config.get("conditions", []) if str(row.get("field", "")).strip()]
                rows[0]["join"] = "And"
                node.config["conditions"] = existing + rows
                self.after_merge(node_id)
                return
            self.insert_step(node_id, port, Filter.key, {"mode": CONDITIONS, "conditions": rows}, "true", FILTER_STEP)
        elif isinstance(request, SortRequest):
            order = "Descending" if request.descending else "Ascending"
            if node.tool == "sort":
                fields = [row for row in node.config.get("fields", []) if row.get("field") != request.field]
                node.config["fields"] = fields + [{"field": request.field, "order": order}]
                self.after_merge(node_id)
                return
            config = {"fields": [{"field": request.field, "order": order}], "nulls_last": True}
            self.insert_step(node_id, port, "sort", config, "out", SORT_STEP)
        elif isinstance(request, RenameRequest | TypeRequest | RemoveRequest):
            self.apply_select(node_id, port, request)
        elif isinstance(request, FillRequest):
            direction = UP if request.up else DOWN
            if node.tool == Fill.key and Fill.configure(node.config)["direction"] == direction:
                fields = list(node.config.get("fields", []))
                if fields and request.field not in fields:
                    node.config["fields"] = fields + [request.field]
                self.after_merge(node_id)
                return
            config = {"fields": [request.field], "direction": direction}
            self.insert_step(node_id, port, Fill.key, config, "out", FILL_UP_STEP if request.up else FILL_DOWN_STEP)
        elif isinstance(request, FormulaRequest):
            self.apply_formula(node_id, port, request)
        else:
            self.apply_structure(node_id, port, request)

    def apply_formula(self, node_id: str, port: str, request: FormulaRequest) -> None:
        node = self.scene.workflow.nodes[node_id]
        row = {"field": request.output or request.field, "type": request.type_name, "expression": request.expression}
        if node.tool == Formula.key and port == "out":
            existing = [r for r in node.config.get("formulas", []) if str(r.get("field", "")).strip() or str(r.get("expression", "")).strip()]
            node.config["formulas"] = existing + [row]
            self.after_merge(node_id)
            return
        self.insert_step(node_id, port, Formula.key, {"formulas": [row]}, "out", COPY_STEP if request.output else TRANSFORM_STEP)

    def apply_structure(self, node_id: str, port: str, request: object) -> None:
        match request:
            case ExpandRequest(field=field, keys=keys, prefix=prefix):
                config = {"fields": [field], "keys": NEWLINE.join(keys), "prefix": prefix, "separator": DEFAULT_SEPARATOR}
                self.insert_step(node_id, port, Unnest.key, config, "out", EXPAND_PREFIX + field)
            case ExplodeRequest(field=field):
                self.insert_step(node_id, port, Explode.key, {"fields": [field]}, "out", EXPAND_PREFIX + field + EXPAND_ROWS_SUFFIX)
            case ParseJsonRequest(field=field):
                self.insert_step(node_id, port, JsonParse.key, {"field": field, "mode": NESTED}, "out", PARSE_STEP)
            case DuplicatesRequest(field=field, keep=keep):
                through = "duplicates" if keep else "unique"
                self.results.prefer(through)
                name = KEEP_DUPLICATES_STEP if keep else REMOVE_DUPLICATES_STEP
                self.insert_step(node_id, port, Unique.key, {"fields": [field]}, through, name)
            case ReplaceRequest(field=field):
                self.insert_step(node_id, port, FindReplace.key, {"fields": [field]}, "out", REPLACE_STEP)
            case SplitRequest(field=field):
                self.insert_step(node_id, port, TextToColumns.key, {"field": field, "delimiter": ","}, "out", SPLIT_STEP)
            case GroupRequest(field=field):
                count = COUNT_NAME if field != COUNT_NAME else COUNT_FALLBACK
                rows = [
                    {"field": field, "action": GROUP_BY, "name": ""},
                    {"field": field, "action": COUNT_ACTION, "name": count},
                ]
                self.insert_step(node_id, port, Summarize.key, {"fields": rows}, "out", GROUP_STEP)
            case UnpivotRequest(field=field):
                self.insert_step(node_id, port, Transpose.key, {"keys": [field]}, "out", UNPIVOT_STEP)

    def apply_select(self, node_id: str, port: str, request: RenameRequest | TypeRequest | RemoveRequest) -> None:
        node = self.scene.workflow.nodes[node_id]
        if node.tool != Select.key:
            row = select_row(request.field)
            change_row(row, request)
            others = isinstance(request, RemoveRequest) and request.others
            config = {"fields": [row], "keep_unlisted": not others}
            self.insert_step(node_id, port, Select.key, config, "out", select_step(request))
            return
        rows = node.config.get("fields")
        if not isinstance(rows, list):
            rows = []
        row = next((row for row in rows if row.get("keep", True) and output_name(row) == request.field), None)
        if row is None:
            row = select_row(request.field)
            rows.append(row)
        change_row(row, request)
        if isinstance(request, RemoveRequest) and request.others:
            for other in rows:
                if other is not row:
                    other["keep"] = False
            node.config["keep_unlisted"] = False
        node.config["fields"] = rows
        self.after_merge(node_id)

    def insert_step(self, node_id: str, port: str, key: str, config: dict[str, object], through: str, name: str) -> None:
        self.scene.blockSignals(True)
        step = self.scene.insert_after(node_id, port, key, config, through)
        self.scene.workflow.nodes[step].note = name
        self.scene.blockSignals(False)
        self.on_edited(True)
        self.on_select(step)

    def after_merge(self, node_id: str) -> None:
        self.on_edited(True)
        self.scene.refresh_node(node_id)
        self.on_select(node_id)

    def state(self) -> str:
        return snapshot(self.scene.workflow, REGISTRY)

    def commit_history(self) -> None:
        self.history_timer.stop()
        self.history.record(self.state())
        self.update_actions()

    def undo(self) -> None:
        self.commit_history()
        self.apply_state(self.history.undo())

    def redo(self) -> None:
        self.commit_history()
        self.apply_state(self.history.redo())

    def apply_state(self, state: str | None) -> None:
        if state is None:
            return
        selected = self.selected
        workflow = restore(state)
        self.preview_timer.stop()
        self.result = None
        self.scene.load(workflow)
        if selected in workflow.nodes:
            self.scene.select_node(selected)
        self.dirty = state != self.saved
        self.update_title()
        self.update_actions()

    def copy_selected(self) -> bool:
        chosen = self.scene.selected_ids()
        if not chosen:
            return False
        text = json.dumps(self.scene.workflow.extract(chosen), indent=2)
        mime = QMimeData()
        mime.setData(CLIPBOARD_MIME, text.encode("utf-8"))
        mime.setText(text)
        QGuiApplication.clipboard().setMimeData(mime)
        return True

    def cut_selected(self) -> None:
        if self.copy_selected():
            self.scene.delete_selected()

    def paste(self, point: QPointF | None = None) -> None:
        mime = QGuiApplication.clipboard().mimeData()
        if mime is None:
            return
        raw = bytes(mime.data(CLIPBOARD_MIME)).decode("utf-8") if mime.hasFormat(CLIPBOARD_MIME) else mime.text()
        try:
            fragment = json.loads(raw)
        except ValueError:
            fragment = None
        if not is_fragment(fragment):
            self.show_notice(EngineError("bad_fragment").message(Level.WARNING))
            return
        self.scene.paste_at(fragment, point if point is not None else self.paste_point())

    def paste_point(self) -> QPointF:
        viewport = self.view.viewport()
        local = viewport.mapFromGlobal(QCursor.pos())
        if viewport.rect().contains(local):
            return self.view.mapToScene(local)
        return self.view.center_point()

    def show_canvas_menu(self, node_id: str | None, screen: QPoint, point: QPointF) -> None:
        menu = QMenu(self)
        if node_id is not None:
            run_to = menu.addAction(self.theme.icon("run_to.svg"), "Run to here")
            run_to.setEnabled(self.job is None)
            run_to.triggered.connect(lambda checked=False: self.run_workflow(node_id))
            menu.addSeparator()
            rename = menu.addAction(self.rename_action.icon(), "Rename…")
            rename.triggered.connect(lambda checked=False: self.rename_selected())
            for action in (self.cut_action, self.copy_action, self.duplicate_action, self.delete_action):
                menu.addAction(action)
        else:
            paste = menu.addAction(self.paste_action.icon(), "Paste")
            paste.triggered.connect(lambda checked=False: self.paste(point))
            menu.addAction(self.select_all_action)
            menu.addSeparator()
            menu.addAction(self.fit_action)
        menu.exec(screen)

    def mark_dirty(self) -> None:
        if not self.dirty:
            self.dirty = True
            self.update_title()

    def update_title(self) -> None:
        name = self.path.name if self.path is not None else "Untitled"
        self.setWindowTitle(("● " if self.dirty else "") + name + " — " + APP_NAME)

    def show_notice(self, message: Message) -> None:
        self.statusBar().showMessage(message.render(), 5000)

    def rename_selected(self) -> None:
        if self.selected is None:
            return
        properties = self.docks[1]
        properties.show()
        properties.raise_()
        self.config.focus_name()

    def show_messages(self) -> None:
        messages = self.docks[MESSAGES_DOCK]
        messages.show()
        messages.raise_()

    def run_to_selected(self) -> None:
        if self.selected is not None:
            self.run_workflow(self.selected)

    def clear_cache(self) -> None:
        self.cache = EMPTY
        self.statusBar().showMessage("Cleared cached results", 3000)

    def set_runnable(self, enabled: bool) -> None:
        self.run_action.setEnabled(enabled)
        self.run_menu_action.setEnabled(enabled)

    def run_workflow(self, target: str | None = None) -> None:
        if self.job is not None:
            return
        workflow = self.scene.workflow
        scope = workflow.upstream(target) | {target} if target is not None and target in workflow.nodes else None
        self.set_runnable(False)
        self.statusBar().showMessage("Running…")
        self.job = RunJob(workflow.copy(), self.context(), scope, self.cache)
        self.job.signals.finished.connect(self.on_finished)
        QThreadPool.globalInstance().start(self.job)
        self.update_actions()

    def on_finished(self, result: RunResult) -> None:
        self.job = None
        self.set_runnable(True)
        self.update_actions()
        self.result = result
        self.cache = result.cache
        self.scene.show_results(result)
        self.messages.set_messages(result.messages, self.labels())
        if not result.ok:
            self.show_messages()
        self.refresh_data()
        errors = len(result.failed_nodes())
        summary = result.messages[-1].render() if result.messages else ""
        if errors:
            summary += " " + str(errors) + " tool(s) failed."
        self.statusBar().showMessage(summary)

    def load(self, workflow: Workflow, path: Path | None) -> None:
        self.path = path
        self.result = None
        self.cache = EMPTY
        self.messages.clear_messages()
        self.scene.load(workflow)
        self.history_timer.stop()
        self.history.reset(self.state())
        self.saved = self.history.current
        self.dirty = False
        self.update_title()
        self.update_actions()
        self.view.fit()

    def new_workflow(self) -> None:
        self.load(Workflow(), None)

    def open_path(self, path: Path) -> None:
        try:
            workflow = Workflow.load(path)
        except EngineError as error:
            QMessageBox.warning(self, APP_NAME, error.message().render())
            return
        self.load(workflow, path.resolve())

    def on_new(self) -> None:
        if self.confirm_discard():
            self.new_workflow()

    def on_open(self) -> None:
        if not self.confirm_discard():
            return
        chosen, _ = QFileDialog.getOpenFileName(self, "Open workflow", str(self.context().base_dir), FILE_FILTER)
        if chosen:
            self.open_path(Path(chosen))

    def save(self) -> bool:
        if self.path is None:
            return self.save_as()
        self.scene.workflow.name = self.path.stem
        self.scene.workflow.save(self.path)
        self.commit_history()
        self.saved = self.history.current
        self.dirty = False
        self.update_title()
        self.statusBar().showMessage("Saved " + str(self.path), 3000)
        return True

    def save_as(self) -> bool:
        chosen, _ = QFileDialog.getSaveFileName(self, "Save workflow", str(self.context().base_dir), FILE_FILTER)
        if not chosen:
            return False
        path = Path(chosen)
        if not path.suffix:
            path = path.with_suffix(".flow")
        self.path = path.resolve()
        return self.save()

    def confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self,
            APP_NAME,
            "Save changes to this workflow?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return self.save()
        return answer == QMessageBox.StandardButton.Discard

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.confirm_discard():
            self.settings.setValue(LAYOUT_KEY, self.saveState(LAYOUT_VERSION))
            event.accept()
        else:
            event.ignore()
