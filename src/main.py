import sys
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QTextEdit,
    QFileDialog,
    QProgressBar,
    QMessageBox,
    QFrame,
)

from config import APP_NAME, DEFAULT_LLM_MODEL, DEFAULT_EMBED_MODEL
from rag_engine import LocalRAGEngine


class IndexWorker(QThread):
    progress = Signal(int, int, str)
    finished_indexing = Signal(int)
    error = Signal(str)

    def __init__(self, engine: LocalRAGEngine, folder: str):
        super().__init__()
        self.engine = engine
        self.folder = folder

    def run(self):
        try:
            count = self.engine.index_folder(
                self.folder,
                progress_callback=lambda cur, tot, msg: self.progress.emit(cur, tot, msg),
            )
            self.finished_indexing.emit(count)
        except Exception as e:
            self.error.emit(str(e))


class AskWorker(QThread):
    answer_ready = Signal(str)
    error = Signal(str)

    def __init__(self, engine: LocalRAGEngine, question: str):
        super().__init__()
        self.engine = engine
        self.question = question

    def run(self):
        try:
            ans = self.engine.ask(self.question)
            self.answer_ready.emit(ans)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — Offline PDF & Research Q&A")
        self.resize(960, 720)

        self.engine = LocalRAGEngine()
        self.index_worker = None
        self.ask_worker = None

        self._build_ui()
        self._refresh_status()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # Top Bar: Controls & Model Settings
        top_bar = QHBoxLayout()

        self.btn_add_folder = QPushButton("Add PDF Folder")
        self.btn_add_folder.setMinimumHeight(36)
        self.btn_add_folder.clicked.connect(self.on_add_folder)

        self.btn_clear_index = QPushButton("Clear Index")
        self.btn_clear_index.setMinimumHeight(36)
        self.btn_clear_index.clicked.connect(self.on_clear_index)

        self.model_input = QLineEdit(DEFAULT_LLM_MODEL)
        self.model_input.setPlaceholderText("Ollama LLM (e.g., qwen2.5:7b)")
        self.model_input.setMaximumWidth(180)
        self.model_input.textChanged.connect(self.on_model_changed)

        self.lbl_index_count = QLabel("Indexed chunks: 0")
        self.lbl_index_count.setStyleSheet("font-weight: bold;")

        top_bar.addWidget(self.btn_add_folder)
        top_bar.addWidget(self.btn_clear_index)
        top_bar.addWidget(QLabel("Model:"))
        top_bar.addWidget(self.model_input)
        top_bar.addStretch()
        top_bar.addWidget(self.lbl_index_count)
        layout.addLayout(top_bar)

        # Progress Bar & Status
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Initializing...")
        self.lbl_status.setStyleSheet("color: #555;")
        layout.addWidget(self.lbl_status)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        # Chat / Q&A History Display
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setFont(QFont("Segoe UI", 10))
        self.chat_display.setPlaceholderText(
            "1. Click 'Add PDF Folder' to ingest textbooks, scanned PDFs, and IEEE papers.\n"
            "2. Ask a question below. Answers are generated strictly from your indexed documents."
        )
        layout.addWidget(self.chat_display, stretch=1)

        # Bottom Question Bar
        bottom_bar = QHBoxLayout()
        self.question_input = QLineEdit()
        self.question_input.setMinimumHeight(40)
        self.question_input.setPlaceholderText("Ask a question about your PDFs...")
        self.question_input.returnPressed.connect(self.on_ask)

        self.btn_ask = QPushButton("Ask")
        self.btn_ask.setMinimumHeight(40)
        self.btn_ask.setMinimumWidth(100)
        self.btn_ask.clicked.connect(self.on_ask)

        bottom_bar.addWidget(self.question_input, stretch=1)
        bottom_bar.addWidget(self.btn_ask)
        layout.addLayout(bottom_bar)

    def _refresh_status(self):
        ok, msg = self.engine.check_ollama_health()
        ocr_msg = "Tesseract OCR: Ready" if self.engine.ocr_available else "Tesseract OCR: Not Found (scanned PDFs skipped)"
        self.lbl_status.setText(f"{msg}  |  {ocr_msg}")
        self.lbl_index_count.setText(f"Indexed chunks: {self.engine.get_indexed_count()}")

    def on_model_changed(self, text: str):
        if text.strip():
            self.engine.llm_model = text.strip()

    def on_add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder Containing PDFs")
        if not folder:
            return

        self.btn_add_folder.setEnabled(False)
        self.btn_ask.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)

        self.index_worker = IndexWorker(self.engine, folder)
        self.index_worker.progress.connect(self._on_index_progress)
        self.index_worker.finished_indexing.connect(self._on_index_finished)
        self.index_worker.error.connect(self._on_worker_error)
        self.index_worker.start()

    def _on_index_progress(self, current: int, total: int, message: str):
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(current)
        self.lbl_status.setText(message)

    def _on_index_finished(self, chunks_added: int):
        self.progress_bar.setVisible(False)
        self.btn_add_folder.setEnabled(True)
        self.btn_ask.setEnabled(True)
        self._refresh_status()
        QMessageBox.information(self, "Indexing Complete", f"Successfully indexed {chunks_added} text chunks.")

    def on_clear_index(self):
        reply = QMessageBox.question(
            self,
            "Clear Search Index",
            "Are you sure you want to delete all indexed PDF chunks?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.engine.clear_index()
            self._refresh_status()
            self.chat_display.clear()

    def on_ask(self):
        question = self.question_input.text().strip()
        if not question:
            return

        self.question_input.clear()
        self.btn_ask.setEnabled(False)
        self.btn_add_folder.setEnabled(False)
        self.lbl_status.setText("Searching local index and generating answer...")

        self.chat_display.append(f"<b>You:</b> {question}<br>")

        self.ask_worker = AskWorker(self.engine, question)
        self.ask_worker.answer_ready.connect(self._on_answer_ready)
        self.ask_worker.error.connect(self._on_worker_error)
        self.ask_worker.start()

    def _on_answer_ready(self, answer: str):
        formatted = answer.replace("\n", "<br>")
        self.chat_display.append(f"<b>Answer:</b><br>{formatted}<br><hr><br>")
        self.btn_ask.setEnabled(True)
        self.btn_add_folder.setEnabled(True)
        self._refresh_status()

    def _on_worker_error(self, err: str):
        self.progress_bar.setVisible(False)
        self.btn_ask.setEnabled(True)
        self.btn_add_folder.setEnabled(True)
        self._refresh_status()
        QMessageBox.critical(self, "Error", err)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
