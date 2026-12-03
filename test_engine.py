"""Unit tests for the Xiangqi engine and AI."""

import unittest
import engine as E
import ai as A


def empty_board():
    return [[None for _ in range(E.FILES)] for _ in range(E.RANKS)]


def put(b, r, f, typ, color):
    b[r][f] = {"type": typ, "color": color}


class EngineTests(unittest.TestCase):
    def test_initial_piece_count(self):
        b = E.initial_board()
        self.assertEqual(sum(1 for row in b for p in row if p), 32)

    def test_initial_legal_moves(self):
        b = E.initial_board()
        self.assertEqual(len(E.legal_moves(b, E.RED)), 44)
        self.assertEqual(len(E.legal_moves(b, E.BLACK)), 44)

    def test_rook_blocked(self):
        b = empty_board()
        put(b, 9, 0, "R", E.RED)
        put(b, 5, 0, "P", E.RED)
        m = E.pseudo_moves(b, 9, 0)
        self.assertIn((8, 0), m)
        self.assertIn((6, 0), m)
        self.assertNotIn((5, 0), m)
        self.assertNotIn((4, 0), m)

    def test_cannon_screen(self):
        b = empty_board()
        put(b, 9, 1, "C", E.RED)
        put(b, 6, 1, "P", E.BLACK)
        put(b, 3, 1, "R", E.BLACK)
        put(b, 2, 1, "R", E.BLACK)
        m = E.pseudo_moves(b, 9, 1)
        self.assertIn((8, 1), m)
        self.assertIn((7, 1), m)
        self.assertNotIn((6, 1), m)
        self.assertIn((3, 1), m)
        self.assertNotIn((2, 1), m)

    def test_horse_leg(self):
        b = empty_board()
        put(b, 9, 4, "N", E.RED)
        self.assertIn((7, 3), E.pseudo_moves(b, 9, 4))
        put(b, 8, 4, "P", E.RED)
        self.assertNotIn((7, 3), E.pseudo_moves(b, 9, 4))

    def test_elephant_river(self):
        b = empty_board()
        put(b, 9, 2, "B", E.RED)
        m = E.pseudo_moves(b, 9, 2)
        self.assertIn((7, 0), m)
        self.assertIn((7, 4), m)
        self.assertTrue(all(r >= 5 for r, f in m))

    def test_palace(self):
        b = empty_board()
        put(b, 9, 4, "K", E.RED)
        put(b, 8, 3, "A", E.RED)
        for rr, ff in E.pseudo_moves(b, 9, 4):
            self.assertTrue(3 <= ff <= 5 and 7 <= rr <= 9)
        for rr, ff in E.pseudo_moves(b, 8, 3):
            self.assertTrue(3 <= ff <= 5 and 7 <= rr <= 9)

    def test_pawn(self):
        b = empty_board()
        put(b, 6, 0, "P", E.RED)
        self.assertEqual(E.pseudo_moves(b, 6, 0), [(5, 0)])
        b2 = empty_board()
        put(b2, 4, 0, "P", E.RED)
        m = E.pseudo_moves(b2, 4, 0)
        self.assertIn((3, 0), m)
        self.assertIn((4, 1), m)

    def test_flying_general(self):
        b = empty_board()
        put(b, 0, 4, "K", E.BLACK)
        put(b, 9, 4, "K", E.RED)
        self.assertIn((0, 4), E.pseudo_moves(b, 9, 4))
        put(b, 5, 4, "P", E.BLACK)
        self.assertNotIn((0, 4), E.pseudo_moves(b, 9, 4))

    def test_pin_illegal(self):
        b = empty_board()
        put(b, 0, 4, "K", E.BLACK)
        put(b, 9, 4, "K", E.RED)
        put(b, 8, 4, "A", E.RED)   # sole shield
        put(b, 6, 4, "R", E.BLACK)
        self.assertFalse(E.in_check(b, E.RED))
        self.assertFalse(E.is_legal_move(b, (8, 4), (7, 3), E.RED))
        self.assertTrue(E.in_check(E.make_move(b, ((8, 4), (7, 3))), E.RED))

    def test_checkmate(self):
        b = empty_board()
        put(b, 0, 4, "K", E.BLACK)
        put(b, 9, 4, "K", E.RED)
        put(b, 1, 3, "R", E.RED)
        put(b, 1, 5, "R", E.RED)
        put(b, 2, 4, "R", E.RED)
        self.assertEqual(E.game_status(b, E.BLACK), "checkmate")


class AITests(unittest.TestCase):
    def test_legal_at_each_depth(self):
        b = E.initial_board()
        legal = E.legal_moves(b, E.RED)
        for lv in (1, 2, 3):
            m = A.choose_move(b, E.RED, lv)
            self.assertIsNotNone(m)
            self.assertIn(m, legal)

    def test_captures_general(self):
        b = empty_board()
        put(b, 0, 4, "K", E.BLACK)
        put(b, 9, 4, "K", E.RED)
        put(b, 5, 4, "R", E.RED)
        m = A.choose_move(b, E.RED, 1)
        self.assertEqual(m[1], (0, 4))

    def test_returns_move(self):
        b = E.initial_board()
        self.assertIsNotNone(A.choose_move(b, E.RED, 2))


if __name__ == "__main__":
    unittest.main(verbosity=2)
