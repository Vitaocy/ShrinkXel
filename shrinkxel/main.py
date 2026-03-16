import sys
import os
from pathlib import Path
from PIL import Image, ImageQt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QListWidget, QListWidgetItem, QComboBox,
    QCheckBox, QMessageBox, QLineEdit, QSizePolicy, QButtonGroup, QSplitter,
    QFrame
)
from PySide6.QtGui import QPixmap, QFont, QPainter, QColor, QBrush, QPen
from PySide6.QtCore import Qt, QSize, Signal, QPoint

INTERPOLATIONS = {
    "Nearest": Image.NEAREST,
    "Bilinear": Image.BILINEAR,
    "Bicubic": Image.BICUBIC,
    "Lanczos": Image.LANCZOS
}

DEFAULT_OUTPUT = Path.home() / "Documents" / "PixelResized"
DEFAULT_OUTPUT.mkdir(parents=True, exist_ok=True)

BASE_BG = QColor(38, 50, 70)
TILE_BG = QColor(48, 62, 86)
TILE_HOVER = QColor(66, 82, 106)
ACCENT = QColor(100, 180, 255)
TEXT_LIGHT = QColor(236, 239, 244)


class TextureWidget(QWidget):
    delete_requested = Signal(object)

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.path = Path(path)
        self.setFixedSize(140, 140)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMouseTracking(True)

        self.frame = QFrame(self)
        self.frame.setObjectName("thumbFrame")
        self.frame.setGeometry(0, 0, 140, 140)
        # убираем закругления, чтобы избежать артефактов с фоном
        self._apply_frame_bg(TILE_BG)

        self.thumb_label = QLabel(self.frame)
        self.thumb_label.setGeometry(6, 18, 128, 82)
        self.thumb_label.setAlignment(Qt.AlignCenter)
        self.thumb_label.setStyleSheet("background: transparent;")

        self.name_label = QLabel(self.frame)
        self.name_label.setGeometry(6, 102, 128, 32)
        self.name_label.setText(self.path.name)
        self.name_label.setStyleSheet(f"font-size:11px; color: {TEXT_LIGHT.name()};")
        self.name_label.setWordWrap(True)
        self.name_label.setToolTip(str(self.path))

        self.overlay_label = QLabel(self.frame)
        self.overlay_label.setGeometry(6, 6, 64, 22)
        self.overlay_label.setAlignment(Qt.AlignCenter)
        self.overlay_label.setStyleSheet("background:#2b3038; color:#fff; font-size:10px; border-radius:4px; padding:2px;")

        self.del_btn = QPushButton('✕', self.frame)
        self.del_btn.setToolTip('Удалить')
        self.del_btn.setGeometry(110, 6, 24, 24)
        self.del_btn.setCursor(Qt.PointingHandCursor)
        self.del_btn.setStyleSheet(
            "QPushButton{background:#ff5c5c; border-radius:12px; color:white; font-weight:bold;}"
            "QPushButton:hover{background:#ff3b3b}"
        )
        self.del_btn.clicked.connect(lambda: self.delete_requested.emit(self))

        self._load_preview()

    def _apply_frame_bg(self, color: QColor):
        # border-radius 0px чтобы не было разницы фона по углам
        self.frame.setStyleSheet(
            f"QFrame#thumbFrame{{background-color: rgb({color.red()},{color.green()},{color.blue()}); border-radius:0px;}}"
        )

    def enterEvent(self, event):
        self._apply_frame_bg(TILE_HOVER)
        return super().enterEvent(event)

    def leaveEvent(self, event):
        self._apply_frame_bg(TILE_BG)
        return super().leaveEvent(event)

    def _load_preview(self):
        try:
            pix = QPixmap(str(self.path))
            if pix.isNull():
                pix = QPixmap(128, 82)
                pix.fill(QColor(120, 120, 120))
            thumb = pix.scaled(128, 82, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.thumb_label.setPixmap(thumb)
        except Exception:
            pix = QPixmap(128, 82)
            pix.fill(QColor(120, 120, 120))
            self.thumb_label.setPixmap(pix)

    def set_overlay(self, size_text: str, method_text: str):
        abbr = method_text[:3].upper()
        text = f"{size_text} {abbr}"
        self.overlay_label.setText(text)


class AddItemWidget(QWidget):
    clicked = Signal()
    dropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setFixedSize(140, 140)
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Добавить файлы или перетащите сюда")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMouseTracking(True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect()

        # заполняем прямоугольник без закруглений, чтобы не было артефактов
        painter.setBrush(QBrush(TILE_BG))
        painter.setPen(Qt.NoPen)
        painter.drawRect(rect)

        circle_radius = 26
        center = QPoint(rect.center().x(), rect.center().y() - 6)
        painter.setBrush(QBrush(ACCENT))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, circle_radius, circle_radius)

        pen = QPen(Qt.white)
        pen.setWidth(4)
        painter.setPen(pen)
        offset = 12
        painter.drawLine(center.x() - offset, center.y(), center.x() + offset, center.y())
        painter.drawLine(center.x(), center.y() - offset, center.x(), center.y() + offset)

        painter.setPen(QColor(TEXT_LIGHT))
        font = painter.font()
        font.setPointSize(9)
        painter.setFont(font)
        text = "Перетащите сюда\nили нажмите"
        text_rect = rect.adjusted(8, center.y() + circle_radius - 2, -8, -8)
        painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, text)
        painter.end()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                for root, _, files in os.walk(str(p)):
                    for f in files:
                        if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                            paths.append(str(Path(root) / f))
            else:
                if p.suffix.lower() in ('.png', '.jpg', '.jpeg'):
                    paths.append(str(p))
        if paths:
            self.dropped.emit(paths)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ShrinkXel")
        self.resize(1200, 700)

        base_font = QFont("Segoe UI", 11)
        self.setFont(base_font)
        self.setStyleSheet(f"background-color: rgb({BASE_BG.red()},{BASE_BG.green()},{BASE_BG.blue()});")

        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)
        splitter.setChildrenCollapsible(False)
        splitter.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        splitter.setMinimumWidth(0)
        self.splitter = splitter
        splitter.splitterMoved.connect(self._on_splitter_moved)

        left_container = QWidget()
        left_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        left_container.setMinimumWidth(0)
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.IconMode)
        self.list_widget.setIconSize(QSize(128, 96))
        self.list_widget.setSpacing(12)
        self.list_widget.setResizeMode(QListWidget.Adjust)
        self.list_widget.setMovement(QListWidget.Static)
        # отключаем стандартную заливку выделения (она рисуется позади виджетов)
        self.list_widget.setStyleSheet(
            f"""
            QListWidget {{
                background: rgb({TILE_BG.red()},{TILE_BG.green()},{TILE_BG.blue()});
                border: none;
            }}
            QListWidget::item {{
                padding: 4px;
            }}
            QListWidget::item:selected {{
                background: transparent;
            }}
            """
        )
        self.list_widget.itemDoubleClicked.connect(self.open_preview)
        left_layout.addWidget(self.list_widget)

        right_container = QWidget()
        right_container.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        right_container.setMinimumWidth(0)
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)

        modes_layout = QHBoxLayout()
        self.btn_original = QPushButton("Original")
        self.btn_resized = QPushButton("Resized")
        self.btn_compare = QPushButton("Compare")
        # стиль кнопок: hover плавный, checked голубой
        button_style = (
            "QPushButton {background-color: #2b3a4d; color: white; border-radius: 4px;}"
            "QPushButton:hover {background-color: #3c4f69;}"
            "QPushButton:checked {background-color: #4da3ff;}"
        )
        for b in (self.btn_original, self.btn_resized, self.btn_compare):
            b.setStyleSheet(button_style)
            b.setCheckable(True)
            b.setMinimumHeight(34)
            b.setMinimumWidth(96)
        self.preview_group = QButtonGroup(self)
        self.preview_group.setExclusive(True)
        self.preview_group.addButton(self.btn_original, 0)
        self.preview_group.addButton(self.btn_resized, 1)
        self.preview_group.addButton(self.btn_compare, 2)
        self.btn_resized.setChecked(True)
        self.preview_group.buttonClicked.connect(lambda _: self.update_preview())

        modes_layout.addWidget(self.btn_original)
        modes_layout.addWidget(self.btn_resized)
        modes_layout.addWidget(self.btn_compare)
        right_layout.addLayout(modes_layout)

        self.preview_label = QLabel("Preview")
        self.preview_label.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.preview_label.setMinimumHeight(360)
        self.preview_label.setStyleSheet("background-color:#d8e7fb; border:1px solid #4c566a; border-radius:6px; color:#2e3440;")
        self.preview_label.setScaledContents(False)
        # Важно: чтобы сплиттер не залипал из-за размера pixmap — даём QLabel политику Ignored
        self.preview_label.setMinimumSize(0, 0)
        self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.preview_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        # последний установленный Policy будет учитываться — гарантируем Ignored повсеместно
        self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        right_layout.addWidget(self.preview_label, 5)

        settings_layout = QHBoxLayout()
        settings_layout.setSpacing(10)
        self.size_combo = QComboBox()
        self.size_combo.addItems(["16x16", "32x32", "64x64", "128x128", "256x256", "512x512"])
        settings_layout.addWidget(QLabel("Size:"))
        settings_layout.addWidget(self.size_combo)
        self.method_combo = QComboBox()
        self.method_combo.addItems(list(INTERPOLATIONS.keys()))
        settings_layout.addWidget(QLabel("Method:"))
        settings_layout.addWidget(self.method_combo)
        self.keep_aspect = QCheckBox("Preserve aspect ratio")
        self.keep_aspect.setChecked(True)
        settings_layout.addWidget(self.keep_aspect)
        right_layout.addLayout(settings_layout)

        self.size_combo.currentIndexChanged.connect(self.update_preview_and_overlays)
        self.method_combo.currentIndexChanged.connect(self.update_preview_and_overlays)
        self.keep_aspect.stateChanged.connect(self.update_preview)

        self.proceed_btn = QPushButton("Proceed")
        self.proceed_btn.setMinimumHeight(44)
        self.proceed_btn.setMinimumWidth(140)
        right_layout.addWidget(self.proceed_btn, alignment=Qt.AlignHCenter)
        self.proceed_btn.clicked.connect(self.process_images)

        folder_layout = QHBoxLayout()
        folder_layout.setSpacing(10)
        self.folder_edit = QLineEdit(str(DEFAULT_OUTPUT))
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setMinimumWidth(260)
        folder_layout.addWidget(QLabel("Save folder:"))
        folder_layout.addWidget(self.folder_edit)
        self.folder_btn = QPushButton("Выбрать...")
        self.folder_btn.setMinimumHeight(32)
        folder_layout.addWidget(self.folder_btn)
        self.folder_btn.clicked.connect(self.select_folder)
        right_layout.addLayout(folder_layout)

        splitter.addWidget(left_container)
        splitter.addWidget(right_container)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([780, 420])

        main_layout.addWidget(splitter)
        self.setCentralWidget(main_widget)

        self.plus_item = None
        self.add_plus_item()

    def add_plus_item(self):
        try:
            if self.plus_item is not None:
                row = self.list_widget.row(self.plus_item)
                if row != -1:
                    self.list_widget.takeItem(row)
        except Exception:
            pass

        self.plus_item = QListWidgetItem()
        self.plus_widget = AddItemWidget()
        self.plus_widget.clicked.connect(self.open_file_dialog)
        self.plus_widget.dropped.connect(self.add_files)
        self.plus_item.setSizeHint(self.plus_widget.sizeHint())
        self.list_widget.addItem(self.plus_item)
        self.list_widget.setItemWidget(self.plus_item, self.plus_widget)

    def open_file_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите изображения", "", "Images (*.png *.jpg *.jpeg)"
        )
        if paths:
            self.add_files(paths)

    def add_files(self, paths):
        try:
            row = self.list_widget.row(self.plus_item)
            if row != -1:
                self.list_widget.takeItem(row)
        except Exception:
            pass

        for path in paths:
            p = Path(path)
            if not p.exists():
                continue
            dup = False
            for i in range(self.list_widget.count()):
                it = self.list_widget.item(i)
                w = self.list_widget.itemWidget(it)
                if isinstance(w, TextureWidget) and w.path == p:
                    dup = True
                    break
            if dup:
                continue

            item = QListWidgetItem()
            tw = TextureWidget(p, parent=self.list_widget)
            tw.set_overlay(self.size_combo.currentText(), self.method_combo.currentText())
            tw.delete_requested.connect(self.remove_item_by_widget)
            item.setSizeHint(tw.size())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, tw)

        self.add_plus_item()

    def remove_item_by_widget(self, widget: QWidget):
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            w = self.list_widget.itemWidget(it)
            if w is widget:
                self.list_widget.takeItem(i)
                self.update_preview()
                return

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = []
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if os.path.isdir(file_path):
                for root, _, files in os.walk(file_path):
                    for f in files:
                        if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                            paths.append(os.path.join(root, f))
            else:
                if file_path.lower().endswith(('.png', '.jpg', '.jpeg')):
                    paths.append(file_path)
        if paths:
            self.add_files(paths)

    def open_preview(self, item):
        self.list_widget.setCurrentItem(item)
        self.update_preview()

    def update_preview_and_overlays(self, *args):
        self.update_preview()
        size_text = self.size_combo.currentText()
        method_text = self.method_combo.currentText()
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            w = self.list_widget.itemWidget(it)
            if isinstance(w, TextureWidget):
                w.set_overlay(size_text, method_text)

    def update_preview(self, *args):
        item = self.list_widget.currentItem()
        if item is None:
            self.preview_label.setText("Preview")
            self.preview_label.setPixmap(QPixmap())
            return

        w = self.list_widget.itemWidget(item)
        if not isinstance(w, TextureWidget):
            self.preview_label.setText("Preview")
            self.preview_label.setPixmap(QPixmap())
            return

        try:
            orig = Image.open(w.path).convert("RGBA")
        except Exception:
            self.preview_label.setText("Ошибка открытия изображения")
            return

        rect = self.preview_label.contentsRect()
        box_w = max(200, rect.width())
        box_h = max(200, rect.height())
        mode = self.preview_group.checkedId()

        if mode == 0:
            canvas = self.fit_into_box(orig, box_w, box_h, interp_display=Image.LANCZOS)
            qpix = self.pil_to_qpixmap(canvas)
            # гарантируем, что QLabel не будет блокировать сплиттер
            self.preview_label.setMinimumSize(0, 0)
            self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            self.preview_label.setPixmap(qpix)
        elif mode == 1:
            small = self.get_resized_pil(orig)
            # В режиме Resized — масштабируем по высоте, чтобы вертикальная подгонка совпадала с оригиналом
            canvas = self.upscale_and_center_for_display(small, box_w, box_h, fit_height=True)
            qpix = self.pil_to_qpixmap(canvas)
            self.preview_label.setMinimumSize(0, 0)
            self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            self.preview_label.setPixmap(qpix)
        else:
            small = self.get_resized_pil(orig)
            # Левая часть — оригинал, масштабируем по высоте, чтобы занять вертикаль
            left = self.fit_into_box(orig, box_w // 2, box_h, interp_display=Image.LANCZOS)
            # Правая часть — ресайз, тоже масштабируем по высоте, чтобы вертикали совпадали
            right = self.upscale_and_center_for_display(small, box_w - (box_w // 2), box_h, fit_height=True)
            canvas = Image.new("RGBA", (box_w, box_h), (216, 231, 251, 255))
            canvas.paste(left, (0, 0), left if left.mode == "RGBA" else None)
            canvas.paste(right, (box_w // 2, 0), right if right.mode == "RGBA" else None)
            qpix = self.pil_to_qpixmap(canvas)
            self.preview_label.setMinimumSize(0, 0)
            self.preview_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            self.preview_label.setPixmap(qpix)

    def get_resized_pil(self, pil_img):
        size_str = self.size_combo.currentText()
        target_w, target_h = map(int, size_str.split("x"))
        method = self.method_combo.currentText()
        interp = INTERPOLATIONS[method]

        img = pil_img.copy()
        if self.keep_aspect.isChecked():
            thumb = img.copy()
            thumb.thumbnail((target_w, target_h), interp)
            canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            tw, th = thumb.size
            paste_x = (target_w - tw) // 2
            paste_y = (target_h - th) // 2
            if thumb.mode == "RGBA":
                canvas.paste(thumb, (paste_x, paste_y), thumb)
            else:
                canvas.paste(thumb, (paste_x, paste_y))
            return canvas
        else:
            return img.resize((target_w, target_h), interp)

    def fit_into_box(self, pil_img, box_w, box_h, interp_display=Image.LANCZOS, bgcolor=(216,231,251)):
        if box_w <= 0 or box_h <= 0:
            return pil_img
        img = pil_img.copy()
        img_w, img_h = img.size

        # масштабируем по высоте (чтобы вертикаль занималась полностью)
        scale = box_h / img_h
        new_w = max(1, int(img_w * scale))
        new_h = max(1, int(img_h * scale))

        img_resized = img.resize((new_w, new_h), interp_display)
        canvas = Image.new("RGBA", (box_w, box_h), tuple(bgcolor) + (255,))

        paste_x = (box_w - new_w) // 2
        paste_y = 0

        canvas.paste(img_resized, (paste_x, paste_y), img_resized if img_resized.mode == "RGBA" else None)
        return canvas

    def upscale_and_center_for_display(self, small_img, box_w, box_h, bgcolor=(216,231,251), fit_height=False):
        """
        small_img: уже уменьшенное изображение (целевой пиксельный размер).
        Если fit_height=True -> масштабируем по высоте (как fit_into_box).
        Если fit_height=False -> вписываем по обеим осям (min scale).
        """
        w, h = small_img.size
        if w == 0 or h == 0 or box_w <= 0 or box_h <= 0:
            return Image.new("RGBA", (max(1, box_w), max(1, box_h)), tuple(bgcolor) + (255,))

        if fit_height:
            scale = box_h / h
        else:
            scale = min(box_w / w, box_h / h)

        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))

        up = small_img.resize((new_w, new_h), Image.NEAREST)
        canvas = Image.new("RGBA", (box_w, box_h), tuple(bgcolor) + (255,))

        paste_x = (box_w - new_w) // 2
        paste_y = (box_h - new_h) // 2

        if up.mode == "RGBA":
            canvas.paste(up, (paste_x, paste_y), up)
        else:
            canvas.paste(up, (paste_x, paste_y))
        return canvas

    def pil_to_qpixmap(self, pil_img):
        if pil_img.mode != "RGBA":
            pil_img = pil_img.convert("RGBA")
        qimg = ImageQt.ImageQt(pil_img)
        return QPixmap.fromImage(qimg)

    def process_images(self):
        size_str = self.size_combo.currentText()
        width, height = map(int, size_str.split("x"))
        method = self.method_combo.currentText()
        interp = INTERPOLATIONS[method]

        save_folder = Path(self.folder_edit.text())
        if not save_folder.exists():
            try:
                save_folder.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", f"Не удалось создать папку: {e}")
                return

        count_processed = 0
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            w = self.list_widget.itemWidget(item)
            if isinstance(w, TextureWidget):
                try:
                    img = Image.open(w.path).convert("RGBA")
                except Exception:
                    continue
                if self.keep_aspect.isChecked():
                    img.thumbnail((width, height), interp)
                else:
                    img = img.resize((width, height), interp)

                out_path = save_folder / w.path.name
                img.save(out_path, format="PNG")
                count_processed += 1

        QMessageBox.information(self, "Готово", f"Обработано {count_processed} файлов.\nСохранено в:\n{save_folder}")

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения", str(DEFAULT_OUTPUT))
        if folder:
            self.folder_edit.setText(folder)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Delete:
            current = self.list_widget.currentItem()
            if current is not None:
                w = self.list_widget.itemWidget(current)
                if isinstance(w, TextureWidget):
                    self.remove_item_by_widget(w)
            return
        return super().keyPressEvent(event)

    def _on_splitter_moved(self, pos, index):
        # при движении сплиттера обновляем превью (безопасно)
        self.update_preview()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
