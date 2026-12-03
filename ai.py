"""Xiangqi AI: negamax with alpha-beta pruning and material evaluation.

Uses the engine's in-place make/unmake so the search never copies the board,
plus a transposition table keyed by a Zobrist-style hash of the position.
"""

import random
import engine as E

VALUE = {"K": 100000, "R": 900, "N": 400, "B": 400, "A": 200, "C": 450, "P": 100}
MATE = 100000

# Stable keys for (piece color, type, square) so hashes are reproducible.
_rng = random.Random(20261116)
ZOBRIST = {}
for _c in (E.RED, E.BLACK):
    for _t in VALUE:
        for _r in range(E.RANKS):
            for _f in range(E.FILES):
                ZOBRIST[(_c, _t, _r, _f)] = _rng.getrandbits(64)
SIDE_KEY = _rng.getrandbits(64)


def hash_board(board, color):
    h = 0
    for r in range(E.RANKS):
        row = board[r]
        for f in range(E.FILES):
            p = row[f]
            if p is not None:
                h ^= ZOBRIST[(p["color"], p["type"], r, f)]
    if color == E.BLACK:
        h ^= SIDE_KEY
    return h


def evaluate(board, color):
    score = 0
    for r in range(E.RANKS):
        for f in range(E.FILES):
            p = board[r][f]
            if not p:
                continue
            v = VALUE[p["type"]]
            if p["type"] == "P":
                advance = (9 - r) if p["color"] == E.RED else r
                v += advance * 8
            score += v if p["color"] == color else -v
    return score


def ordered_moves(board, color, hint=None):
    moves = E.legal_moves(board, color)

    def score(move):
        if hint is not None and move == hint:
            return 10 ** 9
        (fr, ff), (tr, tf) = move
        victim = board[tr][tf]
        if not victim:
            return 0
        attacker = board[fr][ff]
        return VALUE[victim["type"]] - VALUE[attacker["type"]] / 10

    moves.sort(key=score, reverse=True)
    return moves


class Searcher:
    def __init__(self):
        self.nodes = 0
        self.limit = 400000
        self.stopped = False
        self.tt = {}
        self.hints = {}

    def negamax(self, board, color, depth, alpha, beta, ply):
        self.nodes += 1
        if self.nodes > self.limit:
            self.stopped = True
            return evaluate(board, color)
        moves = ordered_moves(board, color, self.hints.get(hash_board(board, color)))
        if not moves:
            return -MATE + ply
        if depth <= 0:
            return evaluate(board, color)

        alpha_orig = alpha
        key = hash_board(board, color)
        entry = self.tt.get(key)
        if entry and entry[0] >= depth:
            flag, val = entry[1], entry[2]
            if flag == 0:
                return val
            if flag == 1 and val > alpha:
                alpha = val
            elif flag == 2 and val < beta:
                beta = val
            if alpha >= beta:
                return val

        best = -10 ** 9
        best_move = None
        for move in moves:
            captured, mover = E.apply_move(board, move)
            score = -self.negamax(board, E.opponent(color), depth - 1, -beta, -alpha, ply + 1)
            E.undo_move(board, move, captured, mover)
            if score > best:
                best = score
                best_move = move
            if best > alpha:
                alpha = best
            if alpha >= beta:
                break
            if self.stopped:
                break

        flag = 0 if alpha_orig < best < beta else (1 if best >= beta else 2)
        self.tt[key] = (depth, flag, best)
        if best_move is not None:
            self.hints[key] = best_move
        return best

    def choose(self, board, color, level):
        self.nodes = 0
        self.stopped = False
        self.limit = 400000
        self.tt = {}
        self.hints = {}
        moves = ordered_moves(board, color, self.hints.get(hash_board(board, color)))
        if not moves:
            return None
        best_score, best_move = -10 ** 9, moves[0]
        alpha, beta = -10 ** 9, 10 ** 9
        for move in moves:
            captured, mover = E.apply_move(board, move)
            score = -self.negamax(board, E.opponent(color), max(1, min(3, level)) - 1,
                                  -beta, -alpha, 1)
            E.undo_move(board, move, captured, mover)
            if score > best_score:
                best_score, best_move = score, move
            if best_score > alpha:
                alpha = best_score
            if self.stopped:
                break
        return best_move


_default = Searcher()


def choose_move(board, color, level):
    return _default.choose(board, color, level)
