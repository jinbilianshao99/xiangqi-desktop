#!/usr/bin/env python3
"""Native GTK desktop Xiangqi (Chinese chess) game."""

import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo

import engine as E
import ai as A

GLYPH = {
    E.RED:   {"K": "帅", "A": "仕", "B": "相", "N": "傌", "R": "俥", "C": "炮", "P": "兵"},
    E.BLACK: {"K": "将", "A": "士", "B": "象", "N": "馬", "R": "車", "C": "砲", "P": "卒"},
}
CN = ["一", "二", "三", "四", "五", "六", "七", "八", "九"]


def side_name(color):
    return "红方" if color == E.RED else "黑方"


def file_number(color, f):
    return 9 - f if color == E.RED else f + 1


def num_token(color, n):
    return CN[n - 1] if color == E.RED else str(n)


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


class Board(Gtk.DrawingArea):
    def __init__(self, app):
        Gtk.DrawingArea.__init__(self)
        self.app = app
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.connect("draw", self.draw_cb)
        self.connect("button-press-event", self.on_click)
        self.set_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        margin = 52
        self.set_size_request(360, 420)
        self.margin = margin

    def geometry(self, w, h):
        unit = min((w - 2 * self.margin) / 8.0, (h - 2 * self.margin) / 9.0)
        ox = (w - 8 * unit) / 2.0
        oy = (h - 9 * unit) / 2.0
        return unit, ox, oy

    def xy(self, r, f, unit, ox, oy):
        return ox + f * unit, oy + r * unit

    def on_click(self, widget, event):
        app = self.app
        if app.ai_thinking or app.game_over:
            return True
        if app.mode == "ai" and app.turn != E.RED:
            return True
        alloc = self.get_allocation()
        unit, ox, oy = self.geometry(alloc.width, alloc.height)
        f = int(round((event.x - ox) / unit))
        r = int(round((event.y - oy) / unit))
        if not (0 <= r < E.RANKS and 0 <= f < E.FILES):
            return True
        cx, cy = self.xy(r, f, unit, ox, oy)
        if (event.x - cx) ** 2 + (event.y - cy) ** 2 > (unit * 0.55) ** 2:
            return True
        app.select_square(r, f)
        return True

    def text(self, cr, center_x, center_y, string, size, color):
        layout = PangoCairo.create_layout(cr)
        fd = Pango.FontDescription("Noto Sans CJK SC " + str(int(size)))
        layout.set_font_description(fd)
        layout.set_text(string, -1)
        iw, ih = layout.get_pixel_size()
        cr.save()
        cr.translate(center_x - iw / 2.0, center_y - ih / 2.0)
        cr.set_source_rgb(*color)
        PangoCairo.show_layout(cr, layout)
        cr.restore()

    def draw_cb(self, widget, cr):
        app = self.app
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        unit, ox, oy = self.geometry(w, h)

        cr.set_source_rgb(0.94, 0.82, 0.61)
        cr.paint()
        cr.set_source_rgb(0.86, 0.70, 0.45)
        cr.rectangle(ox - 14, oy - 14, 8 * unit + 28, 9 * unit + 28)
        cr.fill()
        cr.set_source_rgb(0.98, 0.89, 0.72)
        cr.rectangle(ox - 8, oy - 8, 8 * unit + 16, 9 * unit + 16)
        cr.fill()

        cr.set_source_rgb(0.36, 0.22, 0.11)
        cr.set_line_width(max(1.0, unit * 0.022))
        for r in range(E.RANKS):
            x1, y1 = self.xy(r, 0, unit, ox, oy)
            x2, y2 = self.xy(r, E.FILES - 1, unit, ox, oy)
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
        for f in range(E.FILES):
            xt, yt = self.xy(0, f, unit, ox, oy)
            xb, yb = self.xy(E.RANKS - 1, f, unit, ox, oy)
            if f in (0, E.FILES - 1):
                cr.move_to(xt, yt)
                cr.line_to(xb, yb)
            else:
                xm, ym = self.xy(4, f, unit, ox, oy)
                xn, yn = self.xy(5, f, unit, ox, oy)
                cr.move_to(xt, yt)
                cr.line_to(xm, ym)
                cr.move_to(xn, yn)
                cr.line_to(xb, yb)
        cr.stroke()

        cr.set_line_width(max(1.0, unit * 0.018))
        for corners in (((0, 3), (2, 5)), ((7, 3), (9, 5))):
            (r1, f1), (r2, f2) = corners
            x1, y1 = self.xy(r1, f1, unit, ox, oy)
            x2, y2 = self.xy(r2, f2, unit, ox, oy)
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
            cr.move_to(x2, y1)
            cr.line_to(x1, y2)
        cr.stroke()

        mid_y = oy + 4.5 * unit
        self.text(cr, ox + 2 * unit, mid_y, "楚 河", unit * 0.34, (0.36, 0.22, 0.11))
        self.text(cr, ox + 6 * unit, mid_y, "汉 界", unit * 0.34, (0.36, 0.22, 0.11))

        if app.last_move:
            for (rr, ff), col in ((app.last_move[0], (0.20, 0.55, 0.85)),
                                  (app.last_move[1], (0.85, 0.45, 0.10))):
                cx, cy = self.xy(rr, ff, unit, ox, oy)
                cr.set_source_rgba(*col, 0.45)
                cr.set_line_width(unit * 0.10)
                cr.arc(cx, cy, unit * 0.30, 0, 6.28318530718)
                cr.stroke()

        if app.selected:
            cx, cy = self.xy(app.selected[0], app.selected[1], unit, ox, oy)
            cr.set_source_rgba(0.10, 0.60, 0.30, 0.55)
            cr.set_line_width(unit * 0.08)
            cr.arc(cx, cy, unit * 0.40, 0, 6.28318530718)
            cr.stroke()
        for (rr, ff) in app.targets:
            cx, cy = self.xy(rr, ff, unit, ox, oy)
            occupied = app.board[rr][ff] is not None
            if occupied:
                cr.set_source_rgba(0.90, 0.20, 0.15, 0.55)
                cr.set_line_width(unit * 0.07)
                cr.arc(cx, cy, unit * 0.44, 0, 6.28318530718)
                cr.stroke()
            else:
                cr.set_source_rgba(0.15, 0.55, 0.85, 0.55)
                cr.arc(cx, cy, unit * 0.11, 0, 6.28318530718)
                cr.fill()

        radius = unit * 0.42
        for r in range(E.RANKS):
            for f in range(E.FILES):
                p = app.board[r][f]
                if not p:
                    continue
                cx, cy = self.xy(r, f, unit, ox, oy)
                cr.set_source_rgba(0, 0, 0, 0.25)
                cr.arc(cx + 2, cy + 3, radius, 0, 6.28318530718)
                cr.fill()
                cr.set_source_rgb(0.97, 0.91, 0.76)
                cr.arc(cx, cy, radius, 0, 6.28318530718)
                cr.fill()
                cr.set_source_rgb(0.25, 0.15, 0.08)
                cr.set_line_width(unit * 0.025)
                cr.arc(cx, cy, radius, 0, 6.28318530718)
                cr.stroke()
                cr.set_source_rgb(0.75, 0.55, 0.30)
                cr.set_line_width(unit * 0.015)
                cr.arc(cx, cy, radius * 0.80, 0, 6.28318530718)
                cr.stroke()
                glyph = GLYPH[p["color"]][p["type"]]
                col = (0.72, 0.10, 0.08) if p["color"] == E.RED else (0.10, 0.10, 0.10)
                self.text(cr, cx, cy, glyph, unit * 0.46, col)
        return False


class App(Gtk.Window):
    def __init__(self):
        Gtk.Window.__init__(self, title="中国象棋")
        self.set_default_size(820, 640)
        self.set_border_width(12)
        self.connect("destroy", Gtk.main_quit)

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

        main = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.add(main)

        frame = Gtk.Frame()
        self.board_view = Board(self)
        frame.add(self.board_view)
        main.pack_start(frame, True, True, 0)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.set_size_request(230, -1)
        main.pack_start(panel, False, False, 0)

        title = Gtk.Label()
        title.set_markup("<b>中国象棋</b>")
        title.set_justify(Gtk.Justification.CENTER)
        panel.pack_start(title, False, False, 0)

        self.status = Gtk.Label(label="红方走棋")
        self.status.set_line_wrap(True)
        panel.pack_start(self.status, False, False, 0)

        self.check_label = Gtk.Label(label="")
        self.check_label.set_markup("<b>将军!</b>")
        panel.pack_start(self.check_label, False, False, 0)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        panel.pack_start(sep, False, False, 0)

        panel.pack_start(Gtk.Label(label="对战模式", xalign=0), False, False, 0)
        self.mode_combo = Gtk.ComboBoxText()
        self.mode_combo.append("two", "双人对战")
        self.mode_combo.append("ai", "人机对战 (你执红)")
        self.mode_combo.set_active_id("two")
        self.mode_combo.connect("changed", self.on_mode)
        panel.pack_start(self.mode_combo, False, False, 0)

        panel.pack_start(Gtk.Label(label="AI 难度", xalign=0), False, False, 0)
        self.diff_combo = Gtk.ComboBoxText()
        self.diff_combo.append("1", "简单")
        self.diff_combo.append("2", "中等")
        self.diff_combo.append("3", "困难")
        self.diff_combo.set_active_id("2")
        self.diff_combo.set_sensitive(False)
        self.diff_combo.connect("changed", self.on_diff)
        panel.pack_start(self.diff_combo, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        new_btn = Gtk.Button(label="新开一局")
        new_btn.connect("clicked", self.on_new)
        undo_btn = Gtk.Button(label="悔棋")
        undo_btn.connect("clicked", self.on_undo)
        btns.pack_start(new_btn, True, True, 0)
        btns.pack_start(undo_btn, True, True, 0)
        panel.pack_start(btns, False, False, 0)

        sep2 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        panel.pack_start(sep2, False, False, 0)
        panel.pack_start(Gtk.Label(label="棋谱", xalign=0), False, False, 0)

        store = Gtk.ListStore(str, str, str)
        self.store = store
        tree = Gtk.TreeView(model=store)
        for i, head in enumerate(("回合", "红方", "黑方")):
            renderer = Gtk.CellRendererText()
            col = Gtk.TreeViewColumn(head, renderer, text=i)
            tree.append_column(col)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.add(tree)
        self.tree = tree
        panel.pack_start(scroll, True, True, 0)

        self.new_game()
        self.show_all()
        self.check_label.hide()

    def render(self):
        self.board_view.queue_draw()
        self.status.set_text("对局结束" if self.game_over else
                             ("AI 思考中..." if self.ai_thinking else side_name(self.turn) + "走棋"))
        self.check_label.hide()
        if not self.game_over and E.in_check(self.board, self.turn):
            self.check_label.show()
        self.store.clear()
        for i in range(0, len(self.history), 2):
            red = self.history[i]["notation"] if i < len(self.history) else ""
            black = self.history[i + 1]["notation"] if i + 1 < len(self.history) else ""
            self.store.append((str(i // 2 + 1), red, black))
        if len(self.history) > 1:
            path = Gtk.TreePath(len(self.history) // 2 - 1)
            self.tree.scroll_to_cell(path, None, False, 0, 0)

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

    def on_new(self, widget):
        self.new_game()

    def on_mode(self, widget):
        self.mode = self.mode_combo.get_active_id() or "two"
        self.diff_combo.set_sensitive(self.mode == "ai")
        self.new_game()

    def on_diff(self, widget):
        self.difficulty = int(self.diff_combo.get_active_id() or "2")

    def select_square(self, r, f):
        pos = (r, f)
        if self.selected and pos in self.targets:
            self.make_move(self.selected, pos, self.turn)
            return
        p = self.board[r][f]
        if self.selected and self.selected == pos:
            self.selected, self.targets = None, []
        elif p and p["color"] == self.turn:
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
            GLib.idle_add(self.finish_ai, gen, move)

        threading.Thread(target=worker, daemon=True).start()

    def finish_ai(self, gen, move):
        if gen != self.gen:
            return False
        self.ai_thinking = False
        if move and E.is_legal_move(self.board, move[0], move[1], E.BLACK):
            self.make_move(move[0], move[1], E.BLACK)
        else:
            self.game_over = True
            self.render()
            self.show_result("checkmate")
        return False

    def on_undo(self, widget):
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
        dlg = Gtk.MessageDialog(self, 0, Gtk.MessageType.INFO, Gtk.ButtonsType.OK, title)
        dlg.format_secondary_text(detail)
        dlg.run()
        dlg.destroy()


def main():
    App()
    Gtk.main()


if __name__ == "__main__":
    main()
