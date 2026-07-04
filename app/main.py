import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Slot, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QLineEdit, QTextEdit, QFileDialog, QDockWidget, QListWidget,
    QComboBox, QMessageBox, QStatusBar
)
from PySide6.QtWebEngineWidgets import QWebEngineView

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web' / 'map.html'
OUT = ROOT / 'outputs'
OUT.mkdir(exist_ok=True)

class Bridge(QObject):
    def __init__(self, window):
        super().__init__(); self.window = window

    @Slot(str, float, float)
    def receiveGeometry(self, geojson_text, area, perimeter):
        self.window.current_geojson = geojson_text
        self.window.area_label.setText(f"Alan: {area:,.2f} m² / {area/10000:,.4f} ha")
        self.window.per_label.setText(f"Çevre: {perimeter:,.2f} m")
        self.window.log(f"Polygon alındı | Alan: {area:.2f} m² | Çevre: {perimeter:.2f} m")

    @Slot()
    def clearGeometry(self):
        self.window.current_geojson = None
        self.window.area_label.setText("Alan: -")
        self.window.per_label.setText("Çevre: -")
        self.window.log("Çizim temizlendi")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('ArkeoSAR GEE Pro v0.6.0 - GIS Temeli')
        self.resize(1400, 850)
        self.current_geojson = None
        self._build_ui()
        self._build_webchannel()
        self.statusBar().showMessage('Hazır')

    def _build_ui(self):
        central = QWidget(); main = QVBoxLayout(central); main.setContentsMargins(0,0,0,0)
        toolbar = QHBoxLayout(); toolbar.setContentsMargins(8,6,8,6)
        self.base_combo = QComboBox(); self.base_combo.addItems(['googleSat','googleHybrid','esri','osm'])
        self.base_combo.currentTextChanged.connect(lambda n: self.js(f"setBase('{n}')"))
        self.lat_in = QLineEdit(); self.lat_in.setPlaceholderText('Enlem')
        self.lon_in = QLineEdit(); self.lon_in.setPlaceholderText('Boylam')
        btn_goto = QPushButton('Koordinata Git'); btn_goto.clicked.connect(self.goto_coord)
        btn_clear = QPushButton('Çizimi Sil'); btn_clear.clicked.connect(lambda: self.js('clearDrawings()'))
        btn_export = QPushButton('GeoJSON Kaydet'); btn_export.clicked.connect(self.save_geojson)
        btn_load = QPushButton('GeoJSON Aç'); btn_load.clicked.connect(self.open_geojson)
        for w in [QLabel('Altlık:'), self.base_combo, self.lat_in, self.lon_in, btn_goto, btn_clear, btn_load, btn_export]: toolbar.addWidget(w)
        toolbar.addStretch(1)
        main.addLayout(toolbar)
        self.web = QWebEngineView(); self.web.setUrl(QUrl.fromLocalFile(str(WEB)))
        main.addWidget(self.web, 1)
        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())
        self._left_dock(); self._right_dock(); self._log_dock()

    def _left_dock(self):
        dock = QDockWidget('Araçlar', self); w = QWidget(); lay = QVBoxLayout(w)
        lay.addWidget(QLabel('Çizim araçları haritanın sol üstündedir.'))
        lay.addWidget(QLabel('1) Polygon çiz\n2) Alan/çevre otomatik gelsin\n3) GeoJSON kaydet'))
        self.area_label = QLabel('Alan: -'); self.per_label = QLabel('Çevre: -')
        lay.addWidget(self.area_label); lay.addWidget(self.per_label); lay.addStretch(1)
        dock.setWidget(w); self.addDockWidget(__import__('PySide6.QtCore').QtCore.Qt.LeftDockWidgetArea, dock)

    def _right_dock(self):
        dock = QDockWidget('Katmanlar', self); w = QWidget(); lay = QVBoxLayout(w)
        self.layers = QListWidget(); self.layers.addItems(['Google Satellite', 'Google Hybrid', 'Esri World Imagery', 'OpenStreetMap', 'Fusion Layer (v0.7)'])
        lay.addWidget(QLabel('Katman yöneticisi'))
        lay.addWidget(self.layers)
        dock.setWidget(w); self.addDockWidget(__import__('PySide6.QtCore').QtCore.Qt.RightDockWidgetArea, dock)

    def _log_dock(self):
        dock = QDockWidget('Log', self); self.log_box = QTextEdit(); self.log_box.setReadOnly(True)
        dock.setWidget(self.log_box); self.addDockWidget(__import__('PySide6.QtCore').QtCore.Qt.BottomDockWidgetArea, dock)

    def _build_webchannel(self):
        self.channel = QWebChannel(); self.bridge = Bridge(self); self.channel.registerObject('bridge', self.bridge); self.web.page().setWebChannel(self.channel)

    def js(self, code):
        self.web.page().runJavaScript(code)

    def goto_coord(self):
        try:
            lat = float(self.lat_in.text().replace(',', '.')); lon = float(self.lon_in.text().replace(',', '.'))
            self.js(f'gotoCoord({lat}, {lon}, 17)')
            self.log(f'Koordinata gidildi: {lat}, {lon}')
        except Exception:
            QMessageBox.warning(self, 'Hata', 'Enlem/Boylam sayı olmalı.')

    def save_geojson(self):
        if not self.current_geojson:
            QMessageBox.warning(self, 'Uyarı', 'Önce polygon çiz.'); return
        path, _ = QFileDialog.getSaveFileName(self, 'GeoJSON Kaydet', str(OUT/'polygon.geojson'), 'GeoJSON (*.geojson *.json)')
        if path:
            Path(path).write_text(self.current_geojson, encoding='utf-8')
            self.log(f'GeoJSON kaydedildi: {path}')

    def open_geojson(self):
        path, _ = QFileDialog.getOpenFileName(self, 'GeoJSON Aç', str(ROOT), 'GeoJSON (*.geojson *.json)')
        if path:
            txt = Path(path).read_text(encoding='utf-8')
            safe = json.dumps(txt)
            self.js(f'loadGeoJSON({safe})')
            self.log(f'GeoJSON açıldı: {path}')

    def log(self, msg):
        self.log_box.append(msg); self.statusBar().showMessage(msg)

def main():
    app = QApplication(sys.argv)
    win = MainWindow(); win.show()
    sys.exit(app.exec())

if __name__ == '__main__': main()
