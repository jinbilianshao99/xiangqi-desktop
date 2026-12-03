#!/usr/bin/env python3
"""Qt (PySide6) desktop UI for Xiangqi, reusing engine.py and ai.py."""

import sys
import threading

from PySide6 import QtCore, QtGui, QtWidgets

import engine as E
import ai as A

# Helpers inlined here so the Qt build has no dependency on the GTK app
# (which imports gi and would be pulled into the binary unnecessarily).
GLYPH = {
    E.RED:   {"K": "帅", "A": "仕", "B": "相", "N": "傌", "R": "俥", "C": "炮", "P": "兵"},
    E.BLACK: {"K": "将", "A": "士", "B": "象", "N": "馬", "R": "車", "C": "砲", "P": "卒"},
}
CN_NUM = ["一", "二", "三", "四", "五", "六", "七", "八", "九"]


def side_name(color):
    return "红方" if color == E.RED else "黑方"


def file_number(color, f):
    return 9 - f if color == E.RED else f + 1


def num_token(color, n):
    return CN_NUM[n - 1] if color == E.RED else str(n)


def to_notation(before, frm, to):
    moving = before[frm[0]][frm[1]]
    color = moving["color"]
    char = GLYPH[color][moving["type"]]
    from_num = file_number(color, frm[1])
    if to[0] == frm[0]:
        verb = "平"
    elif (to[0] < frm[0]) if color == E.RED else (to[0] > frm[0]):
        verb = "进"
    else:
        verb = "退"
    if moving["type"] in ("C", "K") and to[1] == frm[1] and to[0] != frm[0]:
        dest = num_token(color, abs(to[0] - frm[0]))
    else:
        dest = num_token(color, file_number(color, to[1]))
    return char + num_token(color, from_num) + verb + dest


class BoardView(QtWidgets.QWidget):
    """Custom-painted board using QPainter; emits a coordinate signal on click."""

    clicked = QtCore.Signal(int, int)

    MARGIN = 46

    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game = game
        self.setMinimumSize(420, 500)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.setMouseTracking(False)

    def _geometry(self):
        w, h = self.width(), self.height()
        unit = min((w - 2 * self.MARGIN) / 8.0, (h - 2 * self.MARGIN) / 9.0)
        unit = max(unit, 12.0)
        ox = (w - 8 * unit) / 2.0
        oy = (h - 9 * unit) / 2.0
        return unit, ox, oy

    def _xy(self, r, f, unit, ox, oy):
        return QtCore.QPointF(ox + f * unit, oy + r * unit)

    def mousePressEvent(self, event):
        g = self.game
        if g.ai_thinking or g.game_over:
            return
        if g.mode == "ai" and g.turn != E.RED:
            return
        unit, ox, oy = self._geometry()
        pos = event.position() if hasattr(event, "position") else event.pos()
        x, y = pos.x(), pos.y()
        f = int(round((x - ox) / unit))
        r = int(round((y - oy) / unit))
        if not (0 <= r < E.RANKS and 0 <= f < E.FILES):
            return
        c = self._xy(r, f, unit, ox, oy)
        if (x - c.x()) ** 2 + (y - c.y()) ** 2 > (unit * 0.55) ** 2:
            return
        self.clicked.emit(r, f)

    def paintEvent(self, event):
        g = self.game
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        unit, ox, oy = self._geometry()
        w, h = self.width(), self.height()

        p.fillRect(self.rect(), QtGui.QColor("#f3e7cd"))
        board_rect = QtCore.QRectF(ox - 14, oy - 14, 8 * unit + 28, 9 * unit + 28)
        p.setBrush(QtGui.QColor("#d8b270"))
        p.setPen(QtCore.Qt.NoPen)
        p.drawRoundedRect(board_rect, 8, 8)
        p.setBrush(QtGui.QColor("#f6dfb6"))
        p.drawRect(QtCore.QRectF(ox - 7, oy - 7, 8 * unit + 14, 9 * unit + 14))

        line = QtGui.QPen(QtGui.QColor("#6a431f"))
        line.setWidthF(max(1.0, unit * 0.022))
        p.setPen(line)
        p.setBrush(QtCore.Qt.NoBrush)
        for r in range(E.RANKS):
            a = self._xy(r, 0, unit, ox, oy)
            b = self._xy(r, E.FILES - 1, unit, ox, oy)
            p.drawLine(a, b)
        for f in range(E.FILES):
            t = self._xy(0, f, unit, ox, oy)
            bot = self._xy(9, f, unit, ox, oy)
            if f in (0, E.FILES - 1):
                p.drawLine(t, bot)
            else:
                m4 = self._xy(4, f, unit, ox, oy)
                m5 = self._xy(5, f, unit, ox, oy)
                p.drawLine(t, m4)
                p.drawLine(m5, bot)

        soft = QtGui.QPen(QtGui.QColor(106, 67, 31, 140))
        soft.setWidthF(max(1.0, unit * 0.018))
        p.setPen(soft)
        for r0, r1 in ((0, 2), (7, 9)):
            a = self._xy(r0, 3, unit, ox, oy)
            b = self._xy(r1, 5, unit, ox, oy)
            p.drawLine(a, b)
            a2 = self._xy(r0, 5, unit, ox, oy)
            b2 = self._xy(r1, 3, unit, ox, oy)
            p.drawLine(a2, b2)

        self._draw_text(p, ox + 2 * unit, oy + 4.5 * unit, "楚 河", unit * 0.34, "#6c4522")
        self._draw_text(p, ox + 6 * unit, oy + 4.5 * unit, "汉 界", unit * 0.34, "#6c4522")

        if g.last_move:
            for pos, col in ((g.last_move[0], QtGui.QColor(51, 140, 220, 110)),
                             (g.last_move[1], QtGui.QColor(220, 115, 25, 110))):
                c = self._xy(pos[0], pos[1], unit, ox, oy)
                pen = QtGui.QPen(col)
                pen.setWidthF(unit * 0.10)
                p.setPen(pen)
                p.setBrush(QtCore.Qt.NoBrush)
                rad = unit * 0.30
                p.drawEllipse(c, rad, rad)

        if g.selected:
            c = self._xy(g.selected[0], g.selected[1], unit, ox, oy)
            pen = QtGui.QPen(QtGui.QColor(26, 153, 76, 150))
            pen.setWidthF(unit * 0.08)
            p.setPen(pen)
            p.setBrush(QtCore.Qt.NoBrush)
            rad = unit * 0.40
            p.drawEllipse(c, rad, rad)
        for (r, f) in g.targets:
            c = self._xy(r, f, unit, ox, oy)
            if g.board[r][f]:
                pen = QtGui.QPen(QtGui.QColor(230, 50, 40, 150))
                pen.setWidthF(unit * 0.07)
                p.setPen(pen)
                p.setBrush(QtCore.Qt.NoBrush)
                rad = unit * 0.44
                p.drawEllipse(c, rad, rad)
            else:
                p.setPen(QtCore.Qt.NoPen)
                p.setBrush(QtGui.QColor(38, 140, 215, 150))
                rad = unit * 0.11
                p.drawEllipse(c, rad, rad)

        radius = unit * 0.42
        font = QtGui.QFont("Noto Sans CJK SC", int(unit * 0.46))
        p.setFont(font)
        for r in range(E.RANKS):
            for f in range(E.FILES):
                piece = g.board[r][f]
                if not piece:
                    continue
                c = self._xy(r, f, unit, ox, oy)
                shadow = QtCore.QRectF(c.x() - radius + 2, c.y() - radius + 3, radius * 2, radius * 2)
                p.setBrush(QtGui.QColor(0, 0, 0, 60))
                p.setPen(QtCore.Qt.NoPen)
                p.drawEllipse(shadow)

                rect = QtCore.QRectF(c.x() - radius, c.y() - radius, radius * 2, radius * 2)
                p.setBrush(QtGui.QColor("#f7efd8"))
                p.setPen(QtGui.QPen(QtGui.QColor("#4a3018"), max(1.0, unit * 0.025)))
                p.drawEllipse(rect)
                inner = radius * 0.80
                p.setBrush(QtCore.Qt.NoBrush)
                p.setPen(QtGui.QPen(QtGui.QColor("#bf8f4f"), max(1.0, unit * 0.015)))
                p.drawEllipse(QtCore.QRectF(c.x() - inner, c.y() - inner, inner * 2, inner * 2))

                glyph = GLYPH[piece["color"]][piece["type"]]
                col = QtGui.QColor("#b7261b") if piece["color"] == E.RED else QtGui.QColor("#23201e")
                p.setPen(col)
                tr = QtCore.QRectF(c.x() - radius, c.y() - radius, radius * 2, radius * 2)
                p.drawText(tr, QtCore.Qt.AlignCenter, glyph)
        p.end()

    def _draw_text(self, p, x, y, text, size, color):
        font = QtGui.QFont("Noto Sans CJK SC", int(size))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QtGui.QColor(color))
        rect = QtCore.QRectF(x - 60, y - 20, 120, 40)
        p.drawText(rect, QtCore.Qt.AlignCenter, text)


class MainWindow(QtWidgets.QMainWindow):
    aiFinished = QtCore.Signal(tuple)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("中国象棋 · Qt")
        self.aiFinished.connect(self.finish_ai)
        self.resize(900, 660)

        self.board = None
        self.turn = E.RED
        self.mode = "two"
        self.difficulty = 2
        self.selected = None
        self.targets = []
        self.last_move = None
        self.history = []
        self.game_over = False
        self.ai_thinking = False
        self.gen = 0

        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        main = QtWidgets.QHBoxLayout(central)
        main.setContentsMargins(12, 12, 12, 12)
        main.setSpacing(12)

        self.view = BoardView(self)
        self.view.clicked.connect(self.select_square)
        main.addWidget(self.view, 3)

        panel = QtWidgets.QVBoxLayout()
        panel.setSpacing(8)
        main.addLayout(panel, 1)

        title = QtWidgets.QLabel("中国象棋")
        title.setAlignment(QtCore.Qt.AlignCenter)
        f = title.font(); f.setPointSize(18); f.setBold(True); title.setFont(f)
        panel.addWidget(title)

        self.status = QtWidgets.QLabel("红方走棋")
        self.status.setAlignment(QtCore.Qt.AlignCenter)
        panel.addWidget(self.status)
        self.check_label = QtWidgets.QLabel("将军!")
        self.check_label.setAlignment(QtCore.Qt.AlignCenter)
        self.check_label.setStyleSheet("color:#c0392b; font-weight:bold;")
        self.check_label.hide()
        panel.addWidget(self.check_label)

        panel.addWidget(QtWidgets.QLabel("对战模式"))
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.addItem("双人对战", "two")
        self.mode_combo.addItem("人机对战（你执红）", "ai")
        self.mode_combo.currentIndexChanged.connect(self.on_mode)
        panel.addWidget(self.mode_combo)

        panel.addWidget(QtWidgets.QLabel("AI 难度"))
        self.diff_combo = QtWidgets.QComboBox()
        self.diff_combo.addItem("简单", 1)
        self.diff_combo.addItem("中等", 2)
        self.diff_combo.addItem("困难", 3)
        self.diff_combo.setCurrentIndex(1)
        self.diff_combo.setEnabled(False)
        self.diff_combo.currentIndexChanged.connect(self.on_diff)
        panel.addWidget(self.diff_combo)

        btn_row = QtWidgets.QHBoxLayout()
        new_btn = QtWidgets.QPushButton("新开一局")
        new_btn.clicked.connect(self.new_game)
        undo_btn = QtWidgets.QPushButton("悔棋")
        undo_btn.clicked.connect(self.on_undo)
        btn_row.addWidget(new_btn)
        btn_row.addWidget(undo_btn)
        panel.addLayout(btn_row)

        panel.addWidget(QtWidgets.QLabel("棋谱"))
        self.history_table = QtWidgets.QTableWidget(0, 3)
        self.history_table.setHorizontalHeaderLabels(["回合", "红方", "黑方"])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.history_table.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        panel.addWidget(self.history_table, 1)

        self.new_game()

    def render(self):
        self.view.update()
        self.status.setText("对局结束" if self.game_over else
                            ("AI 思考中..." if self.ai_thinking else side_name(self.turn) + "走棋"))
        if not self.game_over and E.in_check(self.board, self.turn):
            self.check_label.show()
        else:
            self.check_label.hide()
        self.history_table.setRowCount(0)
        for i in range(0, len(self.history), 2):
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            red = self.history[i]["notation"] if i < len(self.history) else ""
            black = self.history[i + 1]["notation"] if i + 1 < len(self.history) else ""
            self.history_table.setItem(row, 0, QtWidgets.QTableWidgetItem(str(i // 2 + 1)))
            self.history_table.setItem(row, 1, QtWidgets.QTableWidgetItem(red))
            self.history_table.setItem(row, 2, QtWidgets.QTableWidgetItem(black))
        self.history_table.scrollToBottom()

    def new_game(self):
        self.gen += 1
        self.ai_thinking = False
        self.board = E.initial_board()
        self.turn = E.RED
        self.selected = None
        self.targets = []
        self.last_move = None
        self.history = []
        self.game_over = False
        self.render()

    def on_mode(self, index):
        self.mode = self.mode_combo.currentData() or "two"
        self.diff_combo.setEnabled(self.mode == "ai")
        self.new_game()

    def on_diff(self, index):
        self.difficulty = int(self.diff_combo.currentData() or 2)

    def select_square(self, r, f):
        pos = (r, f)
        if self.selected and pos in self.targets:
            self.make_move(self.selected, pos, self.turn)
            return
        piece = self.board[r][f]
        if self.selected and self.selected == pos:
            self.selected, self.targets = None, []
        elif piece and piece["color"] == self.turn:
            self.selected = pos
            self.targets = [to for frm, to in E.legal_moves(self.board, self.turn) if frm == pos]
        else:
            self.selected, self.targets = None, []
        self.render()

    def make_move(self, frm, to, mover):
        if not E.is_legal_move(self.board, frm, to, mover):
            return
        notation = to_notation(self.board, frm, to)
        before = self.board
        self.board = E.make_move(self.board, (frm, to))
        self.history.append({"color": mover, "from": frm, "to": to,
                             "notation": notation, "before": before})
        self.last_move = (frm, to)
        self.selected, self.targets = None, []
        self.turn = E.opponent(mover)
        if E.in_check(self.board, self.turn):
            self.history[-1]["notation"] += "帅" if mover == E.RED else "将"
        status = E.game_status(self.board, self.turn)
        if status != "playing":
            self.game_over = True
        elif self.mode == "ai" and self.turn == E.BLACK:
            self.schedule_ai()
        self.render()
        if self.game_over:
            self.show_result(status)

    def schedule_ai(self):
        self.ai_thinking = True
        self.render()
        gen = self.gen
        board = self.board
        level = self.difficulty

        def worker():
            move = A.choose_move(board, E.BLACK, level)
            self.aiFinished.emit((gen, move))

        threading.Thread(target=worker, daemon=True).start()

    @QtCore.Slot(tuple)
    def finish_ai(self, payload):
        gen, move = payload
        if gen != self.gen:
            return
        self.ai_thinking = False
        if move and E.is_legal_move(self.board, move[0], move[1], E.BLACK):
            self.make_move(move[0], move[1], E.BLACK)
        else:
            self.game_over = True
            self.render()
            self.show_result("checkmate")

    def on_undo(self):
        self.gen += 1
        self.ai_thinking = False
        if not self.history:
            self.render()
            return
        steps = 2 if (self.mode == "ai" and self.history[-1]["color"] == E.BLACK) else 1
        for _ in range(min(steps, len(self.history))):
            self.board = self.history.pop()["before"]
        self.turn = E.opponent(self.history[-1]["color"]) if self.history else E.RED
        self.last_move = (self.history[-1]["from"], self.history[-1]["to"]) if self.history else None
        self.selected, self.targets = None, []
        self.game_over = False
        self.render()

    def show_result(self, status):
        winner = E.opponent(self.turn)
        if status == "checkmate":
            if self.mode == "ai":
                title = "你赢了！" if winner == E.RED else "AI 获胜"
            else:
                title = side_name(winner) + "胜"
            detail = side_name(self.turn) + "被将死，对局结束。"
        else:
            title = "和棋"
            detail = side_name(self.turn) + "无棋可走（困毙），对局结束。"
        QtWidgets.QMessageBox.information(self, title, detail)


def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
