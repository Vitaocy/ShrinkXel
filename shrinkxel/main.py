import sys
import os
from pathlib import Path
from PIL import Image, ImageQt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QListWidget, QListWidgetItem, QComboBox,
    QCheckBox, QMessageBox, QLineEdit, QSizePolicy, QButtonGroup, QSplitter
)
from PySide6.QtGui import QPixmap, QFont, QPainter, QColor, QBrush
from PySide6.QtCore import Qt, QSize, Signal, QEvent

# Интерполяции Pillow
INTERPOLATIONS = {
    "Nearest": Image.NEAREST,
    "Bilinear": Image.BILINEAR,
    "Bicubic": Image.BICUBIC,
    "Lanczos": Image.LANCZOS
}

DEFAULT_OUTPUT = Path.home() / "Documents" / "PixelResized"
DEFAULT_OUTPUT.mkdir(parents=True, exist_ok=True)


class TextureItem(QListWidgetItem):
    def __init__(self, path):
        super().__init__()
        self.path = Path(path)
        self.setText(self.path.name)


class AddItemWidget(QWidget):
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(120, 120)
        self.setAcceptDrops(True)
        self.setToolTip("Добавить файлы или перетащите сюда")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect()
        painter.fillRect(rect, QColor(245, 245, 245))

        circle_radius = 25
        center = rect.center()
        painter.setBrush(QBrush(QColor(100, 180, 255)))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(center, circle_radius, circle_radius)

        pen = painter.pen()
        pen.setColor(Qt.white)
        pen.setWidth(3)
        painter.setPen(pen)

        offset = 10
        painter.drawLine(center.x() - offset, center.y(), center.x() + offset, center.y())
        painter.drawLine(center.x(), center.y() - offset, center.x(), center.y() + offset)

        painter.setPen(QColor(80, 80, 80))
        font = painter.font()
        font.setPointSize(9)
        painter.setFont(font)
        text = "Добавить файлы\nили перетащите сюда"
        text_rect = rect.adjusted(5, center.y() + circle_radius + 5, -5, -5)
        painter.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop, text)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        # при drop - откроем диалог добавления, чтобы унифицировать обработку
        self.clicked.emit()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pixel Resize")
        self.resize(1200, 700)

        base_font = QFont("Segoe UI Semibold", 11)
        self.setFont(base_font)

        # Корневой виджет остаётся, но вместо HBox используем QSplitter
        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)  # просто обёртка, в неё вставим Splitter
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)  # ширина разделителя
        splitter.setChildrenCollapsible(False)  # не сворачивать дочерние виджеты автоматически
        self.splitter = splitter
        self.splitter.installEventFilter(self)


        # ----- ЛЕВАЯ ПАНЕЛЬ: QListWidget -----
        left_container = QWidget()
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.IconMode)
        self.list_widget.setIconSize(QSize(100, 100))
        self.list_widget.setAcceptDrops(True)
        self.list_widget.setSpacing(10)
        self.list_widget.setResizeMode(QListWidget.Adjust)
        self.list_widget.setMovement(QListWidget.Static)
        self.list_widget.itemDoubleClicked.connect(self.open_preview)
        self.list_widget.currentItemChanged.connect(self.update_preview)

        left_layout.addWidget(self.list_widget)
        # при желании можно добавить под списком кнопки/фильтры; пока оставим только список

        # ----- ПРАВАЯ ПАНЕЛЬ: все кнопки + preview -----
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)

        # режимы превью
        modes_layout = QHBoxLayout()
        self.btn_original = QPushButton("Original")
        self.btn_resized = QPushButton("Resized")
        self.btn_compare = QPushButton("Compare")
        for b in (self.btn_original, self.btn_resized, self.btn_compare):
            b.setCheckable(True)
            b.setMinimumHeight(32)
            b.setMinimumWidth(90)
            b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.preview_group = QButtonGroup(self)
        self.preview_group.setExclusive(True)
        self.preview_group.addButton(self.btn_original, 0)
        self.preview_group.addButton(self.btn_resized, 1)
        self.preview_group.addButton(self.btn_compare, 2)
        self.btn_resized.setChecked(True)
        self.preview_group.buttonClicked.connect(lambda btn: self.update_preview())

        modes_layout.addWidget(self.btn_original)
        modes_layout.addWidget(self.btn_resized)
        modes_layout.addWidget(self.btn_compare)
        right_layout.addLayout(modes_layout)

        # preview label
        self.preview_label = QLabel("Preview")
        self.preview_label.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.preview_label.setMinimumHeight(350)
        self.preview_label.setStyleSheet("background-color: #f0f0f0; border: 1px solid #ccc;")
        self.preview_label.setScaledContents(False)
        self.preview_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        right_layout.addWidget(self.preview_label, 5)


        right_container.setMinimumWidth(200)  # минимальная ширина правой панели
        self.preview_label.setMinimumWidth(200)  # минимальная ширина preview_label


        # настройки (size/method/keep_aspect)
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

        # подключаем обновление превью при смене настроек
        self.size_combo.currentIndexChanged.connect(self.update_preview)
        self.method_combo.currentIndexChanged.connect(self.update_preview)
        self.keep_aspect.stateChanged.connect(self.update_preview)

        # кнопка Proceed по центру
        self.proceed_btn = QPushButton("Proceed")
        self.proceed_btn.setMinimumHeight(40)
        self.proceed_btn.setMinimumWidth(120)
        self.proceed_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        right_layout.addWidget(self.proceed_btn, alignment=Qt.AlignHCenter)
        self.proceed_btn.clicked.connect(self.process_images)

        # выбор папки сохранения
        folder_layout = QHBoxLayout()
        folder_layout.setSpacing(10)
        self.folder_edit = QLineEdit(str(DEFAULT_OUTPUT))
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setMinimumWidth(210)
        folder_layout.addWidget(QLabel("Save folder:"))
        folder_layout.addWidget(self.folder_edit)
        self.folder_btn = QPushButton("Выбрать...")
        self.folder_btn.setMinimumHeight(30)
        folder_layout.addWidget(self.folder_btn)
        self.folder_btn.clicked.connect(self.select_folder)
        right_layout.addLayout(folder_layout)

        # ----- добавляем контейнеры в splitter -----
        splitter.addWidget(left_container)
        splitter.addWidget(right_container)

        # Начальные пропорции (треть/две трети)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([800, 400])  # начальные пиксельные размеры можно подкорректировать

        # Вставляем splitter в основной layout
        main_layout.addWidget(splitter)
        self.setCentralWidget(main_widget)

        # Добавляем "плюс-элемент" в конец списка
        self.add_plus_item()

    def add_plus_item(self):
        try:
            if hasattr(self, "plus_item") and self.plus_item is not None:
                row = self.list_widget.row(self.plus_item)
                if row != -1:
                    self.list_widget.takeItem(row)
        except Exception:
            pass

        self.plus_item = QListWidgetItem()
        self.plus_widget = AddItemWidget()
        self.plus_widget.clicked.connect(self.open_file_dialog)
        self.plus_item.setSizeHint(self.plus_widget.sizeHint())
        self.list_widget.addItem(self.plus_item)
        self.list_widget.setItemWidget(self.plus_item, self.plus_widget)

    def open_file_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите изображения", "",
            "Images (*.png *.jpg *.jpeg)"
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
            already = False
            for i in range(self.list_widget.count()):
                item = self.list_widget.item(i)
                if isinstance(item, TextureItem) and item.path == Path(path):
                    already = True
                    break
            if not already:
                item = TextureItem(path)
                pixmap = QPixmap(path).scaled(100, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                item.setIcon(pixmap)
                self.list_widget.addItem(item)

        self.add_plus_item()

    # ---- drag/drop для окна ----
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
                        if f.lower().endswith((".png", ".jpg", ".jpeg")):
                            paths.append(os.path.join(root, f))
            else:
                if file_path.lower().endswith((".png", ".jpg", ".jpeg")):
                    paths.append(file_path)
        if paths:
            self.add_files(paths)

    # ---- preview logic ----
    def open_preview(self, item):
        # двойной клик — сделать элемент текущим и обновить превью
        self.list_widget.setCurrentItem(item)
        self.update_preview()

    def update_preview(self, *args):
        item = self.list_widget.currentItem()
        if not isinstance(item, TextureItem):
            self.preview_label.setText("Preview")
            self.preview_label.setPixmap(QPixmap())
            return

        # получаем доступный размер для предпросмотра (не нулевой)
        rect = self.preview_label.contentsRect()
        box_w = max(200, rect.width())
        box_h = max(200, rect.height())

        mode = self.preview_group.checkedId()  # 0,1,2
        try:
            orig = Image.open(item.path).convert("RGBA")
        except Exception:
            self.preview_label.setText("Ошибка открытия изображения")
            return

        if mode == 0:
            # Original: подгоняем оригинал под box, используем LANCZOS для красивого отображения
            canvas = self.fit_into_box(orig, box_w, box_h, interp_display=Image.LANCZOS)
            qpix = self.pil_to_qpixmap(canvas)
            self.preview_label.setPixmap(qpix)
        elif mode == 1:
            # Resized: сначала получить целевой (маленький) вариант, затем увеличить NEAREST (чтобы были видны блоки)
            small = self.get_resized_pil(orig)  # маленькое изображение в целевых размерах
            canvas = self.upscale_and_center_for_display(small, box_w, box_h)
            qpix = self.pil_to_qpixmap(canvas)
            self.preview_label.setPixmap(qpix)
        else:
            # Compare: слева оригинал (smooth), справа resized (pixelated)
            small = self.get_resized_pil(orig)
            left = self.fit_into_box(orig, box_w // 2, box_h, interp_display=Image.LANCZOS)
            right = self.upscale_and_center_for_display(small, box_w - (box_w // 2), box_h)
            canvas = Image.new("RGBA", (box_w, box_h), (240, 240, 240, 255))
            canvas.paste(left, (0, 0), left if left.mode == "RGBA" else None)
            canvas.paste(right, (box_w // 2, 0), right if right.mode == "RGBA" else None)
            qpix = self.pil_to_qpixmap(canvas)
            self.preview_label.setPixmap(qpix)

    def get_resized_pil(self, pil_img):
        """
        Возвращает PIL Image ровно размера (width, height).
        При keep_aspect=True делает thumbnail и центрирует на canvas (width,height).
        При keep_aspect=False делает прямой resize.
        """
        size_str = self.size_combo.currentText()
        target_w, target_h = map(int, size_str.split("x"))
        method = self.method_combo.currentText()
        interp = INTERPOLATIONS[method]

        img = pil_img.copy()
        if self.keep_aspect.isChecked():
            # делаем thumbnail, затем центрируем на canvas нужного размера
            thumb = img.copy()
            thumb.thumbnail((target_w, target_h), interp)
            canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            tw, th = thumb.size
            paste_x = (target_w - tw) // 2
            paste_y = (target_h - th) // 2
            # если есть альфа — использовать как маску
            if thumb.mode == "RGBA":
                canvas.paste(thumb, (paste_x, paste_y), thumb)
            else:
                canvas.paste(thumb, (paste_x, paste_y))
            return canvas
        else:
            return img.resize((target_w, target_h), interp)

    def fit_into_box(self, pil_img, box_w, box_h, interp_display=Image.LANCZOS, bgcolor=(240,240,240)):
        if box_w <= 0 or box_h <= 0:
            return pil_img
        img = pil_img.copy()
        img_w, img_h = img.size

        scale = box_h / img_h  # масштабируем по высоте ровно, чтобы картинка упиралась сверху и снизу
        new_w = max(1, int(img_w * scale))
        new_h = max(1, int(img_h * scale))

        img_resized = img.resize((new_w, new_h), interp_display)
        canvas = Image.new("RGBA", (box_w, box_h), bgcolor + (255,))

        paste_x = (box_w - new_w) // 2  # центрируем по ширине
        paste_y = 0  # упираемся в верхний край, значит картинка занимает всю высоту

        canvas.paste(img_resized, (paste_x, paste_y), img_resized if img_resized.mode == "RGBA" else None)
        return canvas

    def upscale_and_center_for_display(self, small_img, box_w, box_h, bgcolor=(240,240,240)):
        w, h = small_img.size
        if w == 0 or h == 0 or box_w <= 0 or box_h <= 0:
            return Image.new("RGBA", (max(1, box_w), max(1, box_h)), bgcolor + (255,))

        scale = box_h / h  # масштабируем строго по высоте
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))

        up = small_img.resize((new_w, new_h), Image.NEAREST)
        canvas = Image.new("RGBA", (box_w, box_h), bgcolor + (255,))

        paste_x = (box_w - new_w) // 2  # центрируем по горизонтали
        paste_y = 0  # упираемся в верхний край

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

    # ---- сохранение ----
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
            if isinstance(item, TextureItem):
                try:
                    img = Image.open(item.path).convert("RGBA")
                except Exception:
                    continue
                if self.keep_aspect.isChecked():
                    img.thumbnail((width, height), interp)
                else:
                    img = img.resize((width, height), interp)

                out_path = save_folder / item.path.name
                img.save(out_path, format="PNG")
                count_processed += 1

        QMessageBox.information(self, "Готово", f"Обработано {count_processed} файлов.\nСохранено в:\n{save_folder}")

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения", str(DEFAULT_OUTPUT))
        if folder:
            self.folder_edit.setText(folder)

    def eventFilter(self, obj, event):
        if obj == self.splitter:
            if event.type() == QEvent.MouseButtonRelease:
                # отпустили кнопку мыши на шторке — обновляем превью
                self.update_preview()
        return super().eventFilter(obj, event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
