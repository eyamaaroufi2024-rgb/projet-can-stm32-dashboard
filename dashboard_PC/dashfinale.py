import sys
import time
import math
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer, QPointF, QRectF
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QGridLayout, QGroupBox, QLabel,
                             QPushButton, QComboBox, QTextEdit, QSizePolicy,
                             QFrame)
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QPolygonF, QLinearGradient
import serial
import serial.tools.list_ports

C_BG      = "#070A13"
C_PANEL   = "#0E1322"
C_CARD    = "#131A2E"
C_BORDER  = "#1E294B"
C_TEXT    = "#E2E8F0"
C_MUTED   = "#475569"
C_ONLINE  = "#00E676"
C_OFFLINE = "#EF4444"

C_PINK    = "#F43F5E"
C_AMBER   = "#F59E0B"
C_BLUE    = "#38BDF8"
C_PURPLE  = "#C084FC"
C_GREEN   = "#00E676"   # Batterie · Nour
C_ORANGE  = "#FB923C"   # External Light · Nour

SOF_PATTERN = 0xA5

class SerialReaderThread(QThread):
    frame_received = pyqtSignal(int, list)

    def __init__(self, port, baudrate=115200):
        super().__init__()
        self.port     = port
        self.baudrate = baudrate
        self.running  = True
        self.ser      = None

    def run(self):
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=0.1)
        except Exception as e:
            print(f"[ERREUR] Impossible d'ouvrir {self.port}: {e}")
            return

        state, cmd, payload = "WAIT_SOF", 0, []

        while self.running:
            if self.ser.in_waiting > 0:
                data = self.ser.read(1)
                if not data:
                    continue
                val = data[0]
                if state == "WAIT_SOF":
                    if val == SOF_PATTERN:
                        state = "WAIT_CMD"
                elif state == "WAIT_CMD":
                    cmd, payload = val, []
                    state = "WAIT_DATA"
                elif state == "WAIT_DATA":
                    payload.append(val)
                    if len(payload) == 4:
                        self.frame_received.emit(cmd, payload)
                        state = "WAIT_SOF"
            else:
                time.sleep(0.001)

    def write_cmd(self, cmd_id, data_bytes):
        if self.ser and self.ser.is_open:
            frame = bytearray([SOF_PATTERN, cmd_id]) + bytearray(data_bytes[:4])
            self.ser.write(frame)

    def stop(self):
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.wait()


class CircularGauge(QWidget):
    def __init__(self, title="GAUGE", unit="", min_v=0, max_v=255, color="#FFF"):
        super().__init__()
        self.title  = title
        self.unit   = unit
        self.min_v  = min_v
        self.max_v  = max_v
        self.color  = color
        self.value  = min_v
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(150, 165)

    def set_value(self, val):
        self.value = max(self.min_v, min(self.max_v, val))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h   = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0 + 4
        R      = min(w, h) / 2.0 - 18
        START_DEG = 225
        SPAN_DEG  = 270
        ratio = (self.value - self.min_v) / max(1, self.max_v - self.min_v)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0D1525"))
        p.drawEllipse(QRectF(cx-R-14, cy-R-14, (R+14)*2, (R+14)*2))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#1E2D4A"), 1.5))
        p.drawEllipse(QRectF(cx-R-14, cy-R-14, (R+14)*2, (R+14)*2))

        for i in range(51):
            major     = (i % 5 == 0)
            angle_deg = START_DEG - (i / 50.0) * SPAN_DEG
            angle_rad = math.radians(angle_deg)
            r_out = R + 2
            r_in  = R - (8 if major else 4)
            x1 = cx + r_out * math.cos(angle_rad)
            y1 = cy - r_out * math.sin(angle_rad)
            x2 = cx + r_in  * math.cos(angle_rad)
            y2 = cy - r_in  * math.sin(angle_rad)
            pct = i / 50.0
            if major:
                col = QColor(self.color) if pct <= ratio else QColor("#2A3A5A")
                pw  = 2.5
            else:
                base = QColor(self.color)
                base.setAlphaF(0.4)
                col  = base if pct <= ratio else QColor("#1E2A3E")
                pw   = 1.0
            p.setPen(QPen(col, pw, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        arc_rect = QRectF(cx-(R-14), cy-(R-14), (R-14)*2, (R-14)*2)
        p.setPen(QPen(QColor("#1A2540"), 10, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(arc_rect, int(START_DEG*16), int(-SPAN_DEG*16))
        p.setPen(QPen(QColor(239,68,68,45), 10, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(arc_rect, int((START_DEG-SPAN_DEG*0.85)*16), int(-SPAN_DEG*0.15*16))
        if ratio > 0:
            p.setPen(QPen(QColor(self.color), 10, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(arc_rect, int(START_DEG*16), int(-ratio*SPAN_DEG*16))

        inner_r = R - 28
        p.setPen(QPen(QColor("#1A2540"), 1))
        p.setBrush(QColor("#070A13"))
        p.drawEllipse(QRectF(cx-inner_r, cy-inner_r, inner_r*2, inner_r*2))

        fsize = max(13, int(inner_r * 0.44))
        p.setFont(QFont("Courier New", fsize, QFont.Bold))
        p.setPen(QColor(C_TEXT))
        p.drawText(QRectF(0, cy-fsize*1.1, w, fsize*1.5), Qt.AlignCenter, f"{int(self.value)}")

        u_size = max(8, int(inner_r * 0.22))
        p.setFont(QFont("Courier New", u_size))
        p.setPen(QColor(C_MUTED))
        p.drawText(QRectF(0, cy+inner_r*0.28, w, u_size+6), Qt.AlignCenter, self.unit)

        needle_rad = math.radians(START_DEG - ratio * SPAN_DEG)
        n_len, n_back = R - 20, 16
        p.setPen(QPen(QColor("#FFFFFF"), 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx-n_back*math.cos(needle_rad), cy+n_back*math.sin(needle_rad)),
                   QPointF(cx+n_len*0.5*math.cos(needle_rad), cy-n_len*0.5*math.sin(needle_rad)))
        p.setPen(QPen(QColor(self.color), 2.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx+n_len*0.5*math.cos(needle_rad), cy-n_len*0.5*math.sin(needle_rad)),
                   QPointF(cx+n_len*math.cos(needle_rad), cy-n_len*math.sin(needle_rad)))

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C_TEXT))
        p.drawEllipse(QRectF(cx-6, cy-6, 12, 12))
        p.setBrush(QColor(self.color))
        p.drawEllipse(QRectF(cx-3, cy-3, 6, 6))

        p.setFont(QFont("Courier New", 7))
        p.setPen(QColor(C_MUTED))
        lr = R + 20
        p.drawText(QRectF(cx+lr*math.cos(math.radians(START_DEG))-14,
                          cy-lr*math.sin(math.radians(START_DEG))-6, 28, 12),
                   Qt.AlignCenter, str(self.min_v))
        p.drawText(QRectF(cx+lr*math.cos(math.radians(START_DEG-SPAN_DEG))-14,
                          cy-lr*math.sin(math.radians(START_DEG-SPAN_DEG))-6, 28, 12),
                   Qt.AlignCenter, str(self.max_v))

        t_size = max(8, int(inner_r * 0.18))
        p.setFont(QFont("Courier New", t_size, QFont.Bold))
        p.setPen(QColor(self.color))
        p.drawText(QRectF(0, cy+inner_r+8, w, t_size+8), Qt.AlignCenter, self.title)


class EyaDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EYA • CAN Bus Dashboard — STM32 G474RE")
        self.resize(1500, 850)
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background-color: {C_BG}; color: {C_TEXT}; font-family: Consolas; }}
            QGroupBox {{
                border: 1px solid {C_BORDER}; border-radius: 8px;
                margin-top: 14px; font-size: 10px; font-weight: bold;
                color: {C_MUTED}; padding: 8px;
            }}
            QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
            QComboBox {{
                background: {C_CARD}; border: 1px solid {C_BORDER};
                color: {C_TEXT}; padding: 4px 8px; border-radius: 4px;
            }}
            QTextEdit {{
                background: #040711; color: #10B981;
                border: 1px solid {C_BORDER}; font-size: 11px; border-radius: 4px;
            }}
        """)

        self.reader_thread  = None
        self.rx_counter     = 0
        self.porte_state    = False

        self._blink_state   = False
        self._blink_timer   = QTimer()
        self._blink_timer.timeout.connect(self._blink_porte)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)
        layout.addWidget(self._panel_left(),   2)
        layout.addWidget(self._panel_center(), 5)
        layout.addWidget(self._panel_right(),  2)

    # ══════════════════════════════════════════════════════
    # PANEL GAUCHE
    # Ordre demandé : ABS (haut) → Window Left → Window Right
    #                 → Door Right → External Light
    # ══════════════════════════════════════════════════════
    def _panel_left(self):
        pan  = QWidget()
        vlay = QVBoxLayout(pan)
        vlay.setSpacing(12)
        vlay.setContentsMargins(0, 0, 0, 0)

        # ── Connexion ──
        grp_conn = QGroupBox("CONNEXION SÉRIE")
        g_lay    = QVBoxLayout(grp_conn)
        row_port = QHBoxLayout()
        row_port.addWidget(QLabel("Port :"))
        self.combo_port = QComboBox()
        self._refresh_ports()
        row_port.addWidget(self.combo_port, 1)
        g_lay.addLayout(row_port)

        self.btn_connect = QPushButton("⚡  CONNECTER")
        self.btn_connect.setStyleSheet(f"""
            QPushButton {{ background:#042F1A; color:{C_ONLINE}; border:1px solid {C_ONLINE};
                font-weight:bold; min-height:36px; border-radius:6px; font-size:12px; }}
            QPushButton:hover {{ background:#065028; }}
            QPushButton:disabled {{ color:{C_MUTED}; border-color:{C_MUTED}; background:{C_CARD}; }}
        """)
        self.btn_connect.clicked.connect(self._connect_serial)
        g_lay.addWidget(self.btn_connect)

        self.lbl_status = QLabel("● HORS LIGNE")
        self.lbl_status.setAlignment(Qt.AlignCenter)
        self.lbl_status.setStyleSheet(f"color:{C_OFFLINE}; font-weight:bold; font-size:11px;")
        g_lay.addWidget(self.lbl_status)
        vlay.addWidget(grp_conn)

        # ── ÉVÉNEMENTS BUS CAN : ABS → Window Left → Window Right → External Light ──
        grp_ev = QGroupBox("ÉVÉNEMENTS BUS CAN")
        ev_lay = QVBoxLayout(grp_ev)
        self.ind_abs   = self._make_indicator("🚨  ABS  (CMD 0x50)")
        self.ind_win_l = self._make_indicator("🪟  VITRE GAUCHE  (CMD 0x31)")
        self.ind_win_r = self._make_indicator("🪟  VITRE DROITE  (CMD 0x32)")
        self.ind_light = self._make_indicator("💡  EXTERNAL LIGHT · NOUR  (CMD 0x34)")
        ev_lay.addWidget(self.ind_abs)
        ev_lay.addWidget(self.ind_win_l)
        ev_lay.addWidget(self.ind_win_r)
        ev_lay.addWidget(self.ind_light)
        vlay.addWidget(grp_ev)

        # ── Porte Droite (Eya) ──
        grp_porte = QGroupBox("ACTIONNEUR — PORTE DROITE (EYA)")
        p_lay     = QVBoxLayout(grp_porte)
        self.lbl_porte_state = QLabel("🚪  ÉTAT : FERMÉE")
        self.lbl_porte_state.setAlignment(Qt.AlignCenter)
        self.lbl_porte_state.setStyleSheet(f"""
            background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:6px;
            color:{C_MUTED}; font-weight:bold; font-size:12px; padding:8px;
        """)
        p_lay.addWidget(self.lbl_porte_state)
        self.btn_porte = QPushButton("OUVRIR LA PORTE")
        self.btn_porte.setStyleSheet(f"""
            QPushButton {{ background:#1A0A10; color:{C_PINK}; border:2px solid {C_PINK};
                font-weight:bold; font-size:13px; min-height:50px; border-radius:8px; }}
            QPushButton:hover {{ background:#2D1020; }}
            QPushButton:pressed {{ background:{C_PINK}; color:{C_BG}; }}
        """)
        self.btn_porte.clicked.connect(self._toggle_porte)
        p_lay.addWidget(self.btn_porte)
        vlay.addWidget(grp_porte)

        vlay.addStretch()
        return pan

    # ══════════════════════════════════════════════════════
    # PANEL CENTRE
    # Ligne 1 (haut) : Pression · Vitesse · Température
    # Ligne 2 (dessous) : Débit Air · Batterie
    # (pas de courbe / sparkline)
    # ══════════════════════════════════════════════════════
    def _panel_center(self):
        pan  = QWidget()
        vlay = QVBoxLayout(pan)
        vlay.setSpacing(12)
        vlay.setContentsMargins(0, 0, 0, 0)

        head  = QWidget()
        head.setStyleSheet(f"background:{C_PANEL}; border-radius:8px;")
        h_lay = QHBoxLayout(head)
        h_lay.setContentsMargins(14, 10, 14, 10)
        title = QLabel("EYA AUTOMOTIVE — CAN BUS MONITOR")
        title.setStyleSheet(f"font-weight:bold; font-size:13px; color:{C_PINK};")
        self.lbl_node = QLabel("● NODE : HORS LIGNE")
        self.lbl_node.setStyleSheet(f"color:{C_OFFLINE}; font-weight:bold;")
        self.lbl_rx = QLabel("RX : 0 trames")
        self.lbl_rx.setStyleSheet(f"color:{C_MUTED}; font-size:11px;")
        h_lay.addWidget(title)
        h_lay.addStretch()
        h_lay.addWidget(self.lbl_rx)
        h_lay.addWidget(self.lbl_node)
        vlay.addWidget(head)

        # ── Ligne 1 (haut) : Pression · Vitesse · Température ──
        grp_g1 = QGroupBox("CAPTEURS VÉHICULE — PRESSION / VITESSE / TEMPÉRATURE")
        grid1  = QGridLayout(grp_g1)
        grid1.setSpacing(10)
        self.g_press = CircularGauge("PRESSION · AMINE",    "bar", 0, 255, C_AMBER)
        self.g_speed = CircularGauge("VITESSE · YASSINE",   "rpm", 0, 255, C_BLUE)
        self.g_temp  = CircularGauge("TEMPÉRATURE · SOUHA", "°C",  0, 255, C_PURPLE)
        grid1.addWidget(self.g_press, 0, 0)
        grid1.addWidget(self.g_speed, 0, 1)
        grid1.addWidget(self.g_temp,  0, 2)
        vlay.addWidget(grp_g1, 1)

        # ── Ligne 2 (dessous) : Débit Air · Batterie ──
        grp_g2 = QGroupBox("DÉBIT D'AIR / TENSION BATTERIE")
        grid2  = QGridLayout(grp_g2)
        grid2.setSpacing(10)
        self.g_debit = CircularGauge("DÉBIT AIR · EYA", "L/s", 0, 255, C_PINK)
        self.g_batt  = CircularGauge("BATTERIE · NOUR", "V",   0, 255, C_GREEN)
        grid2.addWidget(self.g_debit, 0, 0)
        grid2.addWidget(self.g_batt,  0, 1)
        vlay.addWidget(grp_g2, 1)

        vlay.addStretch()
        return pan

    # ══════════════════════════════════════════════════════
    # PANEL DROIT
    # ══════════════════════════════════════════════════════
    def _panel_right(self):
        pan  = QWidget()
        vlay = QVBoxLayout(pan)
        vlay.setContentsMargins(0, 0, 0, 0)
        grp_log = QGroupBox("MONITEUR UART — TRAMES DÉCODÉES")
        l_lay   = QVBoxLayout(grp_log)
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        l_lay.addWidget(self.txt_log)
        btn_clear = QPushButton("🗑  EFFACER LE LOG")
        btn_clear.setStyleSheet(f"""
            QPushButton {{ background:{C_CARD}; color:{C_MUTED}; border:1px solid {C_BORDER};
                min-height:30px; border-radius:4px; }}
            QPushButton:hover {{ color:{C_TEXT}; border-color:{C_TEXT}; }}
        """)
        btn_clear.clicked.connect(self.txt_log.clear)
        l_lay.addWidget(btn_clear)
        vlay.addWidget(grp_log)
        return pan

    def _make_indicator(self, text):
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"""
            background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:5px;
            min-height:38px; color:{C_MUTED}; font-weight:bold; font-size:10px; padding:4px;
        """)
        return lbl

    def _refresh_ports(self):
        self.combo_port.clear()
        ports = serial.tools.list_ports.comports()
        for p in ports:
            self.combo_port.addItem(p.device)
        if not ports:
            self.combo_port.addItem("Aucun port détecté")

    def _flash_indicator(self, indicator, color, bg):
        indicator.setStyleSheet(f"""
            background:{bg}; border:2px solid {color}; border-radius:5px;
            min-height:38px; color:{color}; font-weight:bold; font-size:10px; padding:4px;
        """)
        QTimer.singleShot(1500, lambda: indicator.setStyleSheet(f"""
            background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:5px;
            min-height:38px; color:{C_MUTED}; font-weight:bold; font-size:10px; padding:4px;
        """))

    def _blink_porte(self):
        self._blink_state = not self._blink_state
        if self._blink_state:
            self.lbl_porte_state.setStyleSheet(f"""
                background:{C_PINK}; border:1px solid {C_PINK}; border-radius:6px;
                color:{C_BG}; font-weight:bold; font-size:12px; padding:8px;
            """)
        else:
            self.lbl_porte_state.setStyleSheet(f"""
                background:#1A0A10; border:1px solid {C_PINK}; border-radius:6px;
                color:{C_PINK}; font-weight:bold; font-size:12px; padding:8px;
            """)

    def _connect_serial(self):
        port = self.combo_port.currentText()
        if not port or "Aucun" in port:
            return
        self.reader_thread = SerialReaderThread(port)
        self.reader_thread.frame_received.connect(self._on_frame)
        self.reader_thread.start()
        self.btn_connect.setText("✅  CONNECTÉ")
        self.btn_connect.setDisabled(True)
        self.lbl_status.setText("● EN LIGNE")
        self.lbl_status.setStyleSheet(f"color:{C_ONLINE}; font-weight:bold; font-size:11px;")

    def _on_frame(self, cmd_id, payload):
        self.rx_counter += 1
        self.lbl_rx.setText(f"RX : {self.rx_counter} trames")
        t        = time.strftime("%H:%M:%S")
        hex_data = " ".join(f"{b:02X}" for b in payload)

        if cmd_id == 0x23:
            val = payload[3]
            self.g_debit.set_value(val)
            self.lbl_node.setText("● NODE : EN LIGNE")
            self.lbl_node.setStyleSheet(f"color:{C_ONLINE}; font-weight:bold;")
            self.txt_log.append(f'<span style="color:{C_PINK}">[{t}] CMD 0x23 | {hex_data} → DÉBIT AIR = {val}</span>')

        elif cmd_id == 0x20:
            val = payload[3]
            self.g_press.set_value(val)
            self.txt_log.append(f'<span style="color:{C_AMBER}">[{t}] CMD 0x20 | {hex_data} → PRESSION = {val} bar</span>')

        elif cmd_id == 0x21:
            val = payload[3]
            self.g_speed.set_value(val)
            self.txt_log.append(f'<span style="color:{C_BLUE}">[{t}] CMD 0x21 | {hex_data} → VITESSE = {val} rpm</span>')

        elif cmd_id == 0x22:
            val = payload[3]
            self.g_temp.set_value(val)
            self.txt_log.append(f'<span style="color:{C_PURPLE}">[{t}] CMD 0x22 | {hex_data} → TEMP = {val} °C</span>')

        # ── NOUR — Tension Batterie (CAN 0x221 → UART CMD 0x24) ──
        elif cmd_id == 0x24:
            val = payload[3]
            self.g_batt.set_value(val)
            self.txt_log.append(f'<span style="color:{C_GREEN}">[{t}] CMD 0x24 | {hex_data} → BATTERIE = {val} V (Nour)</span>')

        # ── NOUR — External Light feedback (CAN 0x222 → UART CMD 0x34) ──
        elif cmd_id == 0x34:
            self._flash_indicator(self.ind_light, C_ORANGE, "#2D1A00")
            self.txt_log.append(f'<span style="color:{C_ORANGE}">[{t}] 💡 CMD 0x34 | External Light activée sur le bus CAN (Nour)</span>')

        elif cmd_id == 0x33:
            self.txt_log.append(f'<span style="color:{C_PINK}">[{t}] CMD 0x33 | Porte Droite activée sur le bus CAN</span>')

        elif cmd_id == 0x31:
            self._flash_indicator(self.ind_win_l, C_BLUE, "#062040")
            self.txt_log.append(f'<span style="color:{C_BLUE}">[{t}] CMD 0x31 | Vitre Gauche activée</span>')

        elif cmd_id == 0x32:
            self._flash_indicator(self.ind_win_r, C_PURPLE, "#1A0830")
            self.txt_log.append(f'<span style="color:{C_PURPLE}">[{t}] CMD 0x32 | Vitre Droite activée</span>')

        elif cmd_id == 0x50:
            self._flash_indicator(self.ind_abs, C_AMBER, "#2D1A00")
            self.txt_log.append(f'<span style="color:{C_AMBER}">[{t}] 🚨 CMD 0x50 | ALERTE ABS DÉTECTÉE !</span>')

        else:
            self.txt_log.append(f'[{t}] CMD 0x{cmd_id:02X} | {hex_data} → inconnu')

    def _toggle_porte(self):
        if not self.reader_thread or not self.reader_thread.isRunning():
            self.txt_log.append('<span style="color:#EF4444">⚠ Non connecté</span>')
            return
        self.porte_state = not self.porte_state
        t = time.strftime("%H:%M:%S")
        if self.porte_state:
            self.reader_thread.write_cmd(0x33, [0x01, 0x00, 0x00, 0x00])
            self.btn_porte.setText("FERMER LA PORTE")
            self.btn_porte.setStyleSheet(f"""
                QPushButton {{ background:{C_PINK}; color:{C_BG}; border:2px solid {C_PINK};
                    font-weight:bold; font-size:13px; min-height:50px; border-radius:8px; }}
                QPushButton:hover {{ background:#D63050; }}
            """)
            self.lbl_porte_state.setText("🚪  ÉTAT : OUVERTE")
            self.txt_log.append(f'<span style="color:{C_PINK}">[{t}] ✈ TX CMD 0x33 [01 00 00 00] → PORTE OUVERTE</span>')
            self._blink_state = False
            self._blink_timer.start(500)
        else:
            self.reader_thread.write_cmd(0x33, [0x00, 0x00, 0x00, 0x00])
            self.btn_porte.setText("OUVRIR LA PORTE")
            self.btn_porte.setStyleSheet(f"""
                QPushButton {{ background:#1A0A10; color:{C_PINK}; border:2px solid {C_PINK};
                    font-weight:bold; font-size:13px; min-height:50px; border-radius:8px; }}
                QPushButton:hover {{ background:#2D1020; }}
            """)
            self.lbl_porte_state.setText("🚪  ÉTAT : FERMÉE")
            self.txt_log.append(f'<span style="color:{C_MUTED}">[{t}] ✈ TX CMD 0x33 [00 00 00 00] → PORTE FERMÉE</span>')
            self._blink_timer.stop()
            self._blink_state = False
            self.lbl_porte_state.setStyleSheet(f"""
                background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:6px;
                color:{C_MUTED}; font-weight:bold; font-size:12px; padding:8px;
            """)

    def closeEvent(self, event):
        self._blink_timer.stop()
        if self.reader_thread:
            self.reader_thread.stop()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = EyaDashboard()
    win.show()
    sys.exit(app.exec_())