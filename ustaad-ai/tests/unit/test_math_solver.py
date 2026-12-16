"""Unit tests for the deterministic Mathematics Question Solver & Validator."""

from __future__ import annotations

from services.math_solver import solve_math_question


def test_all_eight_quick_examples_solve_and_validate() -> None:
    r1 = solve_math_question("Solve 2x + 4 = 12")
    assert r1.ok and r1.validated and r1.category == "linear"
    assert r1.answer_display == "x = 4"

    r2 = solve_math_question("Calculate 25% of 200")
    assert r2.ok and r2.validated and r2.category == "percentage"
    assert r2.answer_display == "50"

    r3 = solve_math_question("Find the area of a rectangle with length 8 cm and width 5 cm")
    assert r3.ok and r3.validated and r3.category == "geometry"
    assert "40" in r3.answer_display

    r4 = solve_math_question("Calculate 1/2 + 1/4")
    assert r4.ok and r4.validated and r4.category == "fraction"
    assert "3/4" in r4.answer_display

    r5 = solve_math_question("Solve x² - 5x + 6 = 0")
    assert r5.ok and r5.validated and r5.category == "quadratic"
    assert "3" in r5.answer_display and "2" in r5.answer_display

    r6 = solve_math_question("Find the value of sin 30°")
    assert r6.ok and r6.validated and r6.category == "trig"
    assert r6.answer_display == "0.5"

    r7 = solve_math_question("Draw the graph of y = 2x + 1")
    assert r7.ok and r7.validated and r7.category == "graph"
    assert r7.sim_params["m"] == 2.0 and r7.sim_params["b"] == 1.0

    r8 = solve_math_question("8 + 5")
    assert r8.ok and r8.validated and r8.category == "arithmetic"
    assert r8.answer_display == "13"


def test_urdu_digits_and_injection_safety() -> None:
    r_urdu = solve_math_question("۸ + ۵")
    assert r_urdu.ok and r_urdu.answer_display == "13"

    r_evil = solve_math_question("__import__('os').system('echo hacked')")
    assert r_evil.ok is False
