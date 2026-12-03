"""Xiangqi rules engine - pure Python, no GUI dependency.

The public API (initial_board, legal_moves, make_move, in_check, game_status,
etc.) keeps the same semantics.  Internally the hot path used by the AI
threads a king square through instead of rescanning the board, and applies
moves in place rather than copying the whole 9x10 board.
"""

FILES, RANKS = 9, 10
RED, BLACK = "red", "black"


def opponent(color):
    return BLACK if color == RED else RED


def in_board(r, f):
    return 0 <= r < RANKS and 0 <= f < FILES


def initial_board():
    b = [[None for _ in range(FILES)] for _ in range(RANKS)]
    back = ["R", "N", "B", "A", "K", "A", "B", "N", "R"]
    for f in range(FILES):
        b[0][f] = {"type": back[f], "color": BLACK}
        b[9][f] = {"type": back[f], "color": RED}
    for f in (1, 7):
        b[2][f] = {"type": "C", "color": BLACK}
        b[7][f] = {"type": "C", "color": RED}
    for f in range(0, FILES, 2):
        b[3][f] = {"type": "P", "color": BLACK}
        b[6][f] = {"type": "P", "color": RED}
    return b


def find_king(board, color):
    for r in range(RANKS):
        row = board[r]
        for f in range(FILES):
            p = row[f]
            if p is not None and p["type"] == "K" and p["color"] == color:
                return (r, f)
    return None


def is_attacked(board, r, f, by_color, king_pos=None):
    """True if square (r,f) is attacked by any piece of by_color."""
    rows = board
    # Orthogonal rays. Bounds are inlined: this is the hottest loop (~1.8s
    # of the original profile) and in_board() cost 7.4M function calls.
    for dr, df in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        rr, ff, screen = r + dr, f + df, 0
        while 0 <= rr < RANKS and 0 <= ff < FILES:
            p = rows[rr][ff]
            if p is not None:
                if p["color"] == by_color:
                    t = p["type"]
                    if screen == 0 and (t == "R" or t == "K"):
                        return True
                    if screen == 1 and t == "C":
                        return True
                screen += 1
                if screen > 1:
                    break
            rr += dr
            ff += df

    # Horse: it attacks (r,f) from (r+dr,r+df) provided its leg is clear.
    for dr, df, lr, lf in (
        (-2, -1, -1, 0), (-2, 1, -1, 0), (2, -1, 1, 0), (2, 1, 1, 0),
        (-1, -2, 0, -1), (1, -2, 0, -1), (-1, 2, 0, 1), (1, 2, 0, 1)):
        hr, hf = r + dr, f + df
        if 0 <= hr < RANKS and 0 <= hf < FILES:
            lr2, lf2 = r + lr, f + lf
            if 0 <= lr2 < RANKS and 0 <= lf2 < FILES and rows[lr2][lf2] is None:
                hp = rows[hr][hf]
                if hp is not None and hp["color"] == by_color and hp["type"] == "N":
                    return True

    # Elephant (cannot cross the river; eye must be clear).
    for dr, df in ((-2, -2), (-2, 2), (2, -2), (2, 2)):
        er, ef = r + dr, f + df
        if 0 <= er < RANKS and 0 <= ef < FILES:
            side_ok = er >= 5 if by_color == RED else er <= 4
            if side_ok and rows[r + dr // 2][f + df // 2] is None:
                ep = rows[er][ef]
                if ep is not None and ep["color"] == by_color and ep["type"] == "B":
                    return True

    # Advisor (inside palace).
    rmin, rmax = (7, 9) if by_color == RED else (0, 2)
    for dr, df in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        ar, af = r + dr, f + df
        if rmin <= ar <= rmax and 3 <= af <= 5:
            ap = rows[ar][af]
            if ap is not None and ap["color"] == by_color and ap["type"] == "A":
                return True

    # Pawn: one step from behind, or sideways after crossing the river.
    from_rank = r + 1 if by_color == RED else r - 1
    if 0 <= from_rank < RANKS:
        pp = rows[from_rank][f]
        if pp is not None and pp["color"] == by_color and pp["type"] == "P":
            return True
    if (r <= 4 if by_color == RED else r >= 5):
        for pf in (f - 1, f + 1):
            if 0 <= pf < FILES:
                sp = rows[r][pf]
                if sp is not None and sp["color"] == by_color and sp["type"] == "P":
                    return True
    return False


def in_check(board, color, king_pos=None):
    k = king_pos if king_pos is not None else find_king(board, color)
    if k is None:
        return True
    return is_attacked(board, k[0], k[1], opponent(color))


def pseudo_moves(board, r, f):
    p = board[r][f]
    if not p:
        return []
    out = []

    def add(rr, ff):
        if not in_board(rr, ff):
            return False
        t = board[rr][ff]
        if not t or t["color"] != p["color"]:
            out.append((rr, ff))
            return t is None
        return False

    def slide(dr, df, mx):
        for i in range(1, mx + 1):
            rr, ff = r + dr * i, f + df * i
            if not in_board(rr, ff) or not add(rr, ff):
                break

    t = p["type"]
    if t == "R":
        for dr, df, mx in ((-1, 0, 9), (1, 0, 9), (0, -1, 8), (0, 1, 8)):
            slide(dr, df, mx)
    elif t == "C":
        for dr, df in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, ff, screened = r + dr, f + df, False
            while in_board(rr, ff):
                cell = board[rr][ff]
                if not screened:
                    if cell:
                        screened = True
                    else:
                        out.append((rr, ff))
                elif cell:
                    if cell["color"] != p["color"]:
                        out.append((rr, ff))
                    break
                rr += dr
                ff += df
    elif t == "N":
        for dr, df, ldr, ldf in (
            (-2, -1, -1, 0), (-2, 1, -1, 0), (2, -1, 1, 0), (2, 1, 1, 0),
            (-1, -2, 0, -1), (1, -2, 0, -1), (-1, 2, 0, 1), (1, 2, 0, 1)):
            lr, lf = r + ldr, f + ldf
            if in_board(lr, lf) and not board[lr][lf]:
                add(r + dr, f + df)
    elif t == "B":
        for dr, df in ((-2, -2), (-2, 2), (2, -2), (2, 2)):
            rr, ff = r + dr, f + df
            if not in_board(rr, ff):
                continue
            side_ok = rr >= 5 if p["color"] == RED else rr <= 4
            if side_ok and not board[r + dr // 2][f + df // 2]:
                add(rr, ff)
    elif t == "A":
        rmin, rmax = (7, 9) if p["color"] == RED else (0, 2)
        for dr, df in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            rr, ff = r + dr, f + df
            if rmin <= rr <= rmax and 3 <= ff <= 5:
                add(rr, ff)
    elif t == "K":
        rmin, rmax = (7, 9) if p["color"] == RED else (0, 2)
        for dr, df in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            rr, ff = r + dr, f + df
            if rmin <= rr <= rmax and 3 <= ff <= 5:
                add(rr, ff)
        enemy = find_king(board, opponent(p["color"]))
        if enemy and enemy[1] == f:
            step = 1 if enemy[0] > r else -1
            blocked = any(board[rr][f] for rr in range(r + step, enemy[0], step))
            if not blocked:
                out.append(enemy)
    elif t == "P":
        add(r + (-1 if p["color"] == RED else 1), f)
        if (r <= 4 if p["color"] == RED else r >= 5):
            add(r, f - 1)
            add(r, f + 1)
    return out


def apply_move(board, move):
    """Apply move in place; return (captured, mover) for undo_move."""
    (fr, ff), (tr, tf) = move
    captured = board[tr][tf]
    mover = board[fr][ff]
    board[tr][tf] = mover
    board[fr][ff] = None
    return captured, mover


def undo_move(board, move, captured, mover):
    """Undo a move applied by apply_move."""
    (fr, ff), (tr, tf) = move
    board[fr][ff] = mover
    board[tr][tf] = captured


def legal_moves(board, color):
    """All legal moves. King square is located once, moves are applied in
    place instead of copying the board for every candidate."""
    out = []
    king = find_king(board, color)
    if king is None:
        return out
    kr, kf = king
    enemy = opponent(color)
    for r in range(RANKS):
        row = board[r]
        for f in range(FILES):
            p = row[f]
            if p is None or p["color"] != color:
                continue
            moving_king = p["type"] == "K"
            for to in pseudo_moves(board, r, f):
                tr, tf = to
                victim = board[tr][tf]
                # Capturing the enemy general wins immediately - no self-check
                # test is needed (matches the original semantics).
                if victim is not None and victim["type"] == "K":
                    out.append(((r, f), to))
                    continue
                board[tr][tf] = p
                row[f] = None
                safe = not is_attacked(board, tr if moving_king else kr,
                                       tf if moving_king else kf, enemy)
                row[f] = p
                board[tr][tf] = victim
                if safe:
                    out.append(((r, f), to))
    return out


def is_legal_move(board, from_pos, to_pos, color):
    piece = board[from_pos[0]][from_pos[1]]
    if not piece or piece["color"] != color:
        return False
    for frm, to in legal_moves(board, color):
        if frm == from_pos and to == to_pos:
            return True
    return False


def make_move(board, move):
    (fr, ff), (tr, tf) = move
    b = [row[:] for row in board]
    b[tr][tf] = b[fr][ff]
    b[fr][ff] = None
    return b


def game_status(board, side_to_move):
    if not legal_moves(board, side_to_move):
        return "checkmate" if in_check(board, side_to_move) else "stalemate"
    return "playing"
