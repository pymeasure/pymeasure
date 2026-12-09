#
# This file is part of the PyMeasure package.
#
# Copyright (c) 2013-2026 PyMeasure Developers
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
#

from io import StringIO

import pytest

from pymeasure.experiment.sequencer import SequenceEvaluationError, SequenceHandler


def non_empty_lines(text):
    lines = text.split("\n")
    linect = 0
    for line in lines:
        if line.strip() != "":
            linect += 1
    return linect


seq_file_text_1 = """
- "P1", "[1,2]"
-- "P2", "[3, 4, 5]"
"""

seq_file_text_2 = """
- "P1", "[1,2]"
-- "P2", "[3, 4, 5]"
- "P1", "[4,5]"
"""

seq_file_text_3 = """
- "P1", "[1,2]"
-- "P2", "[3, 4, 5]"
--- "P3", "[4, 5, 6]"
"""


@pytest.mark.parametrize("seq_file_text",
                         [
                             (seq_file_text_1,
                              (0, 1),
                              (1, 0),
                              ("P1", "P2")),
                             (seq_file_text_2,
                              (0, 1, 0),
                              (1, 0, 0),
                              ("P1", "P2", "P1")),
                             (seq_file_text_3,
                              (0, 1, 2),
                              (1, 1, 0),
                              ("P1", "P2", "P3")),
                         ])
def test_sequencer(seq_file_text):

    file_text, levels, children, params = seq_file_text
    fd = StringIO(file_text)

    s = SequenceHandler(file_obj=fd)
    assert len(s._sequences) == non_empty_lines(file_text)

    for index, lev in enumerate(levels):
        assert s._sequences[index].level == lev
    for index, c in enumerate(children):
        assert len(s.children(s._sequences[index])) == c

    for index, c in enumerate(params):
        assert s._sequences[index].parameter == c


seq_file_text_err1 = """
- "P1", "[1,2"
-- "P2", "[3, 4, 5]"
"""

seq_file_text_err2 = """
- "P1", "[1,2]"
--- "P2", "[3, 4, 5]"
- "P1", "[4,5]"
"""

seq_file_text_err3 = """
- "P1", "[1,2]"
-- "P2", "[3, 4, 5]"
--- "P3", ""
"""


@pytest.mark.parametrize("seq_file_text_err",
                         [(seq_file_text_err1,
                           SequenceEvaluationError,
                           "SyntaxError, likely unbalanced brackets"),
                          (seq_file_text_err2,
                           SequenceEvaluationError,
                           'Invalid file format: level missing ?'),
                          (seq_file_text_err3,
                           SequenceEvaluationError,
                           "No sequence entered")])
def test_sequencer_errors(seq_file_text_err):

    file_text, exception, exc_text = seq_file_text_err

    fd = StringIO(file_text)

    with pytest.raises(exception, match=exc_text):
        seq = SequenceHandler(file_obj=fd)
        seq.parameters_sequence()


@pytest.mark.parametrize(
    "expression",
    [
        "sorted.__self__.__import__('builtins').abs(-42)",
        "().__class__.__base__.__subclasses__()",
        "__import__('os').listdir('.')",
        "[x for x in range(3)]",
        "(lambda: [1, 2])()",
        "[1, 2][0]",
        "sorted",
        "1 | 2",
        "pi()",
        "arange(*[1, 3])",
        "linspace(**{'start': 0, 'stop': 1})",
        "sorted([3, 1, 2], reverse=False, reverse=True)",
        "b'abc'",
        "~1",
        "unknown_var",
        "unknown_fn()",
    ],
)
def test_eval_string_rejects_unsafe_expressions(expression):
    with pytest.raises(SequenceEvaluationError):
        SequenceHandler.eval_string(expression, log_enabled=False)


def test_eval_string_rejects_duplicate_keyword_arguments():
    with pytest.raises(SequenceEvaluationError, match="SyntaxError"):
        SequenceHandler.eval_string(
            "sorted([3, 1, 2], reverse=False, reverse=True)",
            log_enabled=False,
        )


def test_load_and_parameters_sequence_rejects_attribute_escape():
    fd = StringIO('- "P1", "sorted.__self__.__import__(\'builtins\').abs(-1)"\n')
    seq = SequenceHandler(file_obj=fd)
    with pytest.raises(SequenceEvaluationError):
        seq.parameters_sequence()


def test_eval_string_allows_safe_math_and_sequence_expressions():
    import numpy as np

    assert np.array_equal(SequenceHandler.eval_string("  [1, 2, 3]  "), np.array([1, 2, 3]))
    assert np.array_equal(SequenceHandler.eval_string("1, 2, 3"), np.array((1, 2, 3)))
    assert np.array_equal(SequenceHandler.eval_string("(1, 2, 3)"), np.array((1, 2, 3)))
    assert np.array_equal(SequenceHandler.eval_string("['a', 'b']"), np.array(["a", "b"]))
    assert np.array_equal(SequenceHandler.eval_string("range(-2, 3, 2)"), np.array([-2, 0, 2]))
    assert np.array_equal(
        SequenceHandler.eval_string("sorted([3, 1, 2], reverse=True)"),
        np.array([3, 2, 1]),
    )
    assert np.array_equal(
        SequenceHandler.eval_string("list(range(3))"),
        np.array([0, 1, 2]),
    )
    assert np.allclose(
        SequenceHandler.eval_string("exp(linspace(0, 1, 3))"),
        np.exp(np.linspace(0, 1, 3)),
    )
    assert np.allclose(
        SequenceHandler.eval_string("-pi + 2 * sin(pi / 2) + e**2 - (5 // 2) + (7 % 3)"),
        np.array(-np.pi + 2 * np.sin(np.pi / 2) + np.e**2 - (5 // 2) + (7 % 3)),
    )
