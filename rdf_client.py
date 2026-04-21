#!/usr/bin/env python3
"""
RDF Query Client - Desktop GUI for Fuseki SPARQL endpoints
"""

import json
import os
import sys
import requests
import rdflib
from datetime import datetime
from pathlib import Path
from rdflib.plugins.sparql import prepareQuery
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QMessageBox,
    QFrame,
    QStatusBar,
    QProgressBar,
    QScrollArea,
    QListWidget,
    QListWidgetItem,
    QListView,
    QHeaderView,
    QSizePolicy,
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPalette, QColor


class ValidateThread(QThread):
    finished = Signal(bool, str)

    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        try:
            g = rdflib.Graph()
            prepareQuery(self.query)
            self.finished.emit(True, "Query is valid")
        except Exception as e:
            self.finished.emit(False, str(e))


class QueryThread(QThread):
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, url, query):
        super().__init__()
        self.url = url
        self.query = query

    def run(self):
        try:
            query_upper = self.query.strip().upper()
            if query_upper.startswith("SELECT") or query_upper.startswith("ASK"):
                response = requests.get(
                    self.url,
                    params={"query": self.query},
                    headers={"Accept": "application/sparql-results+json"},
                    timeout=60,
                )
            else:
                response = requests.post(
                    self.url,
                    data={"query": self.query},
                    headers={
                        "Accept": "application/sparql-results+json",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    timeout=60,
                )
            response.raise_for_status()
            try:
                result = response.json()
            except json.JSONDecodeError:
                result = {"raw": response.text}

            self.finished.emit(result)
        except requests.exceptions.RequestException as e:
            self.error.emit(str(e))
        except Exception as e:
            self.error.emit(str(e))


class FusekiClient(QMainWindow):
    def __init__(self):
        super().__init__()
        self.current_url = ""
        self.current_dataset = ""
        self.query_thread = None
        self.query_history = []  # List of full queries
        self.query_history_previews = []  # Short previews

        # History folder
        self.history_dir = Path(__file__).parent / "history"
        self.history_dir.mkdir(exist_ok=True)

        self.init_ui()

    def get_dataset_history_dir(self, dataset_name):
        if dataset_name:
            # Create subfolder for dataset
            safe_name = dataset_name.replace("/", "_").replace("\\", "_")
            return self.history_dir / safe_name
        return self.history_dir

    def load_history(self, dataset_name=None):
        self.query_history.clear()
        self.query_history_previews.clear()

        # Only load if we have a dataset name or current_dataset set
        target_dataset = dataset_name or self.current_dataset
        if not target_dataset:
            self.update_history()
            return

        target_dir = self.get_dataset_history_dir(target_dataset)

        try:
            if target_dir.exists():
                files = sorted(
                    target_dir.glob("*.txt"), key=os.path.getmtime, reverse=True
                )
                for f in files[:10]:
                    try:
                        with open(f, "r") as fp:
                            query = fp.read()
                        self.query_history.append(query)
                        preview = query[:70] + "..." if len(query) > 70 else query
                        preview = preview.replace("\n", " ").replace("  ", " ")
                        self.query_history_previews.append(preview)
                    except Exception:
                        pass
        except Exception:
            pass

        self.update_history()

    def init_ui(self):
        self.setWindowTitle("RDF Query Client")
        self.setMinimumSize(1400, 900)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0e1117;
            }
            QLabel {
                color: #c5c6c7;
                font-size: 13px;
            }
            QLineEdit, QComboBox, QTextEdit {
                background-color: #262730;
                color: #c5c6c7;
                border: 1px solid #31333f;
                border-radius: 6px;
                padding: 10px 12px;
                font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #ff4b4b;
            }
            QComboBox {
                padding-right: 30px;
            }
            QPushButton {
                background-color: #ff4b4b;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 24px;
                font-size: 14px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #ff6b6b;
            }
            QPushButton:disabled {
                background-color: #31333f;
                color: #666b76;
            }
            QPushButton[secondary="true"] {
                background-color: #31333f;
                color: #c5c6c7;
            }
            QPushButton[secondary="true"]:hover {
                background-color: #3d3f47;
            }
            QTableWidget {
                background-color: #262730;
                color: #c5c6c7;
                gridline-color: #31333f;
                border: 1px solid #31333f;
                border-radius: 6px;
            }
            QTableWidget::item {
                padding: 10px 8px;
                border: none;
            }
            QHeaderView::section {
                background-color: #1e1e24;
                color: #c5c6c7;
                padding: 12px 8px;
                border: none;
                font-weight: 500;
            }
            QTabWidget::pane {
                border: 1px solid #31333f;
                border-radius: 8px;
                background-color: #262730;
            }
            QTabBar::tab {
                background-color: #1e1e24;
                color: #666b76;
                padding: 12px 24px;
                border: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #31333f;
                color: #ffffff;
            }
            QTabBar::tab:hover:!selected {
                background-color: #2a2b32;
                color: #a0a3ab;
            }
            QScrollBar:vertical {
                background-color: #1e1e24;
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background-color: #3d3f47;
                border-radius: 4px;
            }
            QScrollBar:horizontal {
                background-color: #1e1e24;
                height: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:horizontal {
                background-color: #3d3f47;
                border-radius: 4px;
            }
            * {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            }
        """)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        query_panel = self.create_query_panel()
        main_content = self.create_main_content()

        main_layout.addWidget(query_panel, 380)
        main_layout.addWidget(main_content, 1)

        central.setLayout(main_layout)

        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #0e1117;
                color: #666b76;
                font-size: 12px;
                padding: 4px 12px;
            }
        """)
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def create_query_panel(self):
        panel = QFrame()
        panel.setObjectName("queryPanel")
        panel.setStyleSheet("""
            #queryPanel {
                background-color: #1e1e24;
                border-right: 1px solid #31333f;
            }
        """)
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 24, 20, 24)
        layout.setSpacing(16)

        title = QLabel("SPARQL Query")
        title.setStyleSheet("""
            font-size: 20px;
            font-weight: 700;
            color: #ffffff;
            padding-bottom: 8px;
        """)
        layout.addWidget(title)

        self.query_editor = QTextEdit()
        self.query_editor.setPlaceholderText(
            "Enter your SPARQL query here...\n\n"
            "Example:\n"
            "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>\n"
            "SELECT ?s ?p ?o WHERE { ?s ?p ?o } LIMIT 100"
        )
        self.query_editor.setMinimumHeight(200)
        self.query_editor.setStyleSheet("""
            QTextEdit {
                background-color: #262730;
                font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
                font-size: 13px;
                line-height: 1.6;
            }
        """)
        self.query_editor.textChanged.connect(self.on_query_changed)
        layout.addWidget(self.query_editor)

        self.validation_label = QLabel("")
        self.validation_label.setStyleSheet(
            "color: #fc8181; font-size: 12px; padding: 4px 0;"
        )
        layout.addWidget(self.validation_label)

        button_layout = QHBoxLayout()

        self.execute_btn = QPushButton("Execute Query")
        self.execute_btn.setEnabled(False)
        self.execute_btn.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.execute_btn.clicked.connect(self.validate_and_execute)
        button_layout.addWidget(self.execute_btn)

        layout.addLayout(button_layout)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setMaximum(0)
        self.progress.setFixedHeight(4)
        self.progress.setStyleSheet("""
            QProgressBar {
                background-color: #31333f;
                border: none;
                border-radius: 2px;
                height: 4px;
            }
            QProgressBar::chunk {
                background-color: #ff4b4b;
                border-radius: 2px;
            }
        """)
        layout.addWidget(self.progress)

        results_title = QLabel("Results")
        results_title.setStyleSheet(
            "font-size: 18px; font-weight: 600; color: #ffffff; padding-top: 12px;"
        )
        layout.addWidget(results_title)

        self.results_tabs = QTabWidget()

        self.table_view = QTableWidget()
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_view.setShowGrid(False)
        self.table_view.verticalHeader().setVisible(False)
        self.table_view.horizontalHeader().setStretchLastSection(True)
        self.results_tabs.addTab(self.table_view, "Table")

        raw_scroll = QScrollArea()
        raw_scroll.setWidgetResizable(True)
        raw_scroll.setStyleSheet("border: none; background-color: transparent;")

        self.raw_view = QTextEdit()
        self.raw_view.setReadOnly(True)
        self.raw_view.setStyleSheet("""
            QTextEdit {
                background-color: #262730;
                font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
                font-size: 12px;
                color: #69b74c;
                padding: 12px;
            }
        """)

        raw_scroll.setWidget(self.raw_view)
        self.results_tabs.addTab(raw_scroll, "Raw JSON")

        layout.addWidget(self.results_tabs)

        panel.setLayout(layout)
        return panel

    def create_main_content(self):
        main = QFrame()
        main.setStyleSheet("background-color: #0e1117;")
        layout = QVBoxLayout()
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        title = QLabel("RDF Query Client")
        title.setStyleSheet("""
            font-size: 22px;
            font-weight: 700;
            color: #ffffff;
            padding-bottom: 16px;
        """)
        layout.addWidget(title)

        layout.addWidget(self.separator())

        server_label = QLabel("Server")
        server_label.setStyleSheet(
            "font-weight: 600; color: #808080; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px;"
        )
        layout.addWidget(server_label)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("http://localhost:3030")
        self.url_input.setText("http://localhost:3030")
        self.url_input.returnPressed.connect(self.connect_server)
        layout.addWidget(self.url_input)

        connect_btn = QPushButton("Connect")
        connect_btn.setProperty("secondary", "true")
        connect_btn.clicked.connect(self.connect_server)
        layout.addWidget(connect_btn)

        self.connection_status = QLabel("Disconnected")
        self.connection_status.setStyleSheet("color: #666b76; font-size: 12px;")
        layout.addWidget(self.connection_status)

        layout.addWidget(self.separator())

        dataset_label = QLabel("Dataset")
        dataset_label.setStyleSheet(
            "font-weight: 600; color: #808080; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px;"
        )
        layout.addWidget(dataset_label)

        dataset_row = QHBoxLayout()
        dataset_row.setSpacing(8)

        self.dataset_combo = QComboBox()
        self.dataset_combo.setEnabled(False)
        dataset_row.addWidget(self.dataset_combo)

        self.refresh_datasets_btn = QPushButton("↻")
        self.refresh_datasets_btn.setFixedWidth(36)
        self.refresh_datasets_btn.setProperty("secondary", "true")
        self.refresh_datasets_btn.setToolTip("Refresh datasets")
        self.refresh_datasets_btn.clicked.connect(self.refresh_datasets)
        self.refresh_datasets_btn.setEnabled(False)
        dataset_row.addWidget(self.refresh_datasets_btn)

        layout.addLayout(dataset_row)

        layout.addWidget(self.separator())

        history_label = QLabel("Query History")
        history_label.setStyleSheet(
            "font-weight: 600; color: #808080; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px;"
        )
        layout.addWidget(history_label)

        history_scroll = QScrollArea()
        history_scroll.setWidgetResizable(True)
        history_scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
        """)

        self.history_list = QListWidget()
        self.history_list.setMinimumHeight(200)
        self.history_list.setMaximumHeight(300)
        self.history_list.setSpacing(4)
        self.history_list.itemClicked.connect(self.on_history_clicked)
        self.history_list.setStyleSheet("""
            QListWidget {
                background-color: #262730;
                border: 1px solid #31333f;
                border-radius: 6px;
                font-size: 12px;
                padding: 8px;
            }
            QListWidget::item {
                background-color: #31333f;
                border-radius: 4px;
                padding: 8px;
                margin-bottom: 4px;
            }
            QListWidget::item:selected {
                background-color: #ff4b4b;
            }
            QListWidget::item:hover {
                background-color: #3d3f47;
            }
        """)

        history_scroll.setWidget(self.history_list)
        layout.addWidget(history_scroll)

        layout.addStretch()

        main.setLayout(layout)
        return main

    def separator(self):
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background-color: #31333f; min-height: 1px;")
        return sep

    def validate_query(self):
        query = self.query_editor.toPlainText().strip()
        if not query:
            self.validation_label.setText("Enter a query to validate")
            return

        self.validate_btn.setEnabled(False)
        self.validation_label.setText("Validating...")
        self.validation_label.setStyleSheet("color: #f6ad55; font-size: 12px;")

        self.validate_thread = ValidateThread(query)
        self.validate_thread.finished.connect(self.on_validation_finished)
        self.validate_thread.start()

    def on_validation_finished(self, valid, message):
        self.validate_btn.setEnabled(True)
        if valid:
            self.validation_label.setText("✓ Query is valid")
            self.validation_label.setStyleSheet("color: #69b74c; font-size: 12px;")
        else:
            self.validation_label.setText(f"✗ {message}")
            self.validation_label.setStyleSheet("color: #fc8181; font-size: 12px;")

    def on_query_changed(self):
        query = self.query_editor.toPlainText().strip()
        self.execute_btn.setEnabled(
            bool(query) and bool(self.dataset_combo.currentText())
        )
        if not query:
            self.validation_label.setText("")

    def connect_server(self):
        url = self.url_input.text().strip()
        if not url:
            self.show_error("Please enter a Fuseki server URL")
            return

        url = url.rstrip("/")
        self.current_url = url
        self.connection_status.setText("Connecting...")
        self.connection_status.setStyleSheet("color: #f6ad55; font-size: 12px;")
        self.status_bar.showMessage("Connecting to server...")

        try:
            datasets_url = f"{url}/$/datasets"
            response = requests.get(datasets_url, timeout=10)
            response.raise_for_status()
            raw_text = response.text

            try:
                data = response.json()
                datasets = data.get("datasets", [])
            except json.JSONDecodeError:
                # If not JSON, try to parse as plain text (one dataset per line)
                self.dataset_combo.clear()
                for line in raw_text.strip().split("\n"):
                    line = line.strip()
                    if line:
                        self.dataset_combo.addItem(line)
                datasets = []

            self.dataset_combo.clear()

            # Handle both list format and other formats
            if isinstance(datasets, list):
                for ds in datasets:
                    if isinstance(ds, dict):
                        ds_name = (
                            ds.get("ds.name", "")
                            or ds.get("dsName", "")
                            or ds.get("name", "")
                            or ds.get("datasetName", "")
                        )
                    elif isinstance(ds, str):
                        ds_name = ds
                    else:
                        ds_name = str(ds)

                    # Clean up the name
                    if ds_name.startswith("/"):
                        ds_name = ds_name[1:]
                    if ds_name.endswith("/"):
                        ds_name = ds_name[:-1]
                    if ds_name:
                        self.dataset_combo.addItem(ds_name)

            if self.dataset_combo.count() > 0:
                self.dataset_combo.setEnabled(True)
                self.refresh_datasets_btn.setEnabled(True)
                self.connection_status.setText("Connected")
                self.connection_status.setStyleSheet("color: #69b74c; font-size: 12px;")
                self.status_bar.showMessage(
                    f"Connected - {self.dataset_combo.count()} dataset(s)"
                )
                self.dataset_combo.currentIndexChanged.connect(self.on_dataset_changed)

                # Auto-select first dataset and load its history
                first_dataset = self.dataset_combo.currentText()
                if first_dataset:
                    self.current_dataset = first_dataset
                    ds_dir = self.get_dataset_history_dir(first_dataset)
                    ds_dir.mkdir(exist_ok=True)
                    self.load_history(first_dataset)
            else:
                self.connection_status.setText("No datasets found")
                self.connection_status.setStyleSheet("color: #f6ad55; font-size: 12px;")

        except requests.exceptions.RequestException as e:
            self.connection_status.setText("Connection failed")
            self.connection_status.setStyleSheet("color: #fc8181; font-size: 12px;")
            self.show_error(f"Failed to connect:\n{str(e)}")

    def on_dataset_changed(self):
        new_dataset = self.dataset_combo.currentText()
        if new_dataset != self.current_dataset:
            self.current_dataset = new_dataset
            ds_dir = self.get_dataset_history_dir(new_dataset)
            ds_dir.mkdir(exist_ok=True)
            self.load_history(new_dataset)
        self.on_query_changed()

    def refresh_datasets(self):
        if not self.current_url:
            return
        self.connect_server()

    def on_history_clicked(self, item):
        index = self.history_list.row(item)
        if 0 <= index < len(self.query_history):
            full_query = self.query_history[index]
            self.query_editor.setPlainText(full_query)

    def validate_and_execute(self):
        query = self.query_editor.toPlainText().strip()
        if not query:
            return

        self.validation_label.setText("Validating...")
        self.validation_label.setStyleSheet("color: #f6ad55; font-size: 12px;")
        self.execute_btn.setEnabled(False)

        try:
            g = rdflib.Graph()
            prepareQuery(query)
            self.validation_label.setText("✓ Valid")
            self.validation_label.setStyleSheet("color: #69b74c; font-size: 12px;")
            self.execute_query()
        except Exception as e:
            self.validation_label.setText(f"✗ {str(e)}")
            self.validation_label.setStyleSheet("color: #fc8181; font-size: 12px;")
            self.execute_btn.setEnabled(True)

    def execute_query(self):
        query = self.query_editor.toPlainText().strip()
        if not query:
            return

        dataset = self.dataset_combo.currentText()
        if not dataset:
            self.show_warning("Please select a dataset first")
            return

        query_url = f"{self.current_url}/{dataset}/sparql"

        self.execute_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.status_bar.showMessage("Executing query...")

        self.query_thread = QueryThread(query_url, query)
        self.query_thread.finished.connect(self.on_query_finished)
        self.query_thread.error.connect(self.on_query_error)
        self.query_thread.start()

        if query not in self.query_history:
            preview = query[:70] + "..." if len(query) > 70 else query
            preview = preview.replace("\n", " ").replace("  ", " ")
            self.query_history.insert(0, query)  # Store full query
            self.query_history_previews.insert(0, preview)  # Store preview
            if len(self.query_history) > 10:
                self.query_history.pop()
                self.query_history_previews.pop()
            self.update_history()

        # Save to file
        self.save_history(query)

    def on_query_finished(self, data):
        self.progress.setVisible(False)
        self.execute_btn.setEnabled(True)
        self.status_bar.showMessage("Query completed")

        try:
            if "results" in data and "bindings" in data["results"]:
                bindings = data["results"]["bindings"]
                variables = data.get("head", {}).get("vars", [])

                if bindings:
                    self.table_view.setRowCount(0)
                    self.table_view.setColumnCount(len(variables))
                    self.table_view.setHorizontalHeaderLabels(variables)

                    for row_data in bindings:
                        row = self.table_view.rowCount()
                        self.table_view.insertRow(row)
                        for col, var in enumerate(variables):
                            cell = row_data.get(var, {})
                            value = cell.get("value", "")
                            item = QTableWidgetItem(str(value))
                            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                            self.table_view.setItem(row, col, item)

                    header = self.table_view.horizontalHeader()
                    for i in range(len(variables) - 1):
                        header.setSectionResizeMode(
                            i, QHeaderView.ResizeMode.ResizeToContents
                        )
                    header.setSectionResizeMode(
                        len(variables) - 1, QHeaderView.ResizeMode.Stretch
                    )
                else:
                    self.table_view.setRowCount(0)
                    self.table_view.setColumnCount(0)
            else:
                self.table_view.setRowCount(0)
                self.table_view.setColumnCount(0)

            raw_json = json.dumps(data, indent=2)
            self.raw_view.setPlainText(raw_json)

            self.results_tabs.setCurrentIndex(0)

        except Exception as e:
            self.show_error(f"Error parsing results:\n{str(e)}")

    def on_query_error(self, error_msg):
        self.progress.setVisible(False)
        self.execute_btn.setEnabled(True)
        self.status_bar.showMessage("Query failed")
        self.raw_view.setPlainText(f"Error: {error_msg}")
        self.show_error(f"Query failed:\n{error_msg}")

    def update_history(self):
        self.history_list.clear()
        for i, preview in enumerate(self.query_history_previews, 1):
            item = QListWidgetItem(f"{i}. {preview}")
            item.setToolTip("Click to load full query")
            self.history_list.addItem(item)

    def save_history(self, query):
        try:
            target_dir = self.get_dataset_history_dir(self.current_dataset)
            target_dir.mkdir(exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"query_{timestamp}.txt"
            filepath = target_dir / filename
            with open(filepath, "w") as fp:
                fp.write(query)

            # Keep only last 10 files
            files = sorted(
                target_dir.glob("query_*.txt"), key=os.path.getmtime, reverse=True
            )
            for f in files[10:]:
                try:
                    f.unlink()
                except Exception:
                    pass
        except Exception:
            pass

    def show_error(self, message):
        QMessageBox.critical(self, "Error", message)

    def show_warning(self, message):
        QMessageBox.warning(self, "Warning", message)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#0e1117"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#c5c6c7"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#262730"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#1e1e24"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#31333f"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#ffffff"))
    app.setPalette(palette)

    window = FusekiClient()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
