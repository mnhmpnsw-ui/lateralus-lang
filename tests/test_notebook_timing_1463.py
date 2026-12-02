"""Regression tests for issue #1463: notebook cell timings recorded and
exported 1,000x too large.

execute_cell converted seconds to milliseconds and then passed that number
to NotebookOutput.timing, which expects seconds and converts again - a
125 ms cell was recorded as 125000.0 ms. These checks pin the reporter's
reproduction verbatim plus the export path and both outcome branches.
"""
from unittest.mock import patch

from lateralus_lang.notebook import Notebook, NotebookExecutor, NotebookOutput


def run_with_clock(nb):
    """Execute with the reporter's pinned clock: cell 1 spans 0.125 s,
    cell 2 spans 0.125 s (1.0 -> 1.125)."""
    with patch("lateralus_lang.notebook.time.perf_counter",
               side_effect=[0.0, 0.125, 1.0, 1.125]):
        NotebookExecutor().execute_notebook(nb)
    return [c.outputs[-1].elapsed_ms for c in nb.cells]


def test_reporter_reproduction_verbatim():
    nb = Notebook()
    nb.add_code("print(42)")
    nb.add_code("1 / 0")
    assert run_with_clock(nb) == [125.0, 125.0]
    assert "125000.00ms" not in nb.export_html()
    assert "125.00ms" in nb.export_html()


def test_timing_output_contract_is_seconds():
    # The public constructor documents seconds and stores milliseconds.
    out = NotebookOutput.timing(0.125)
    assert out.elapsed_ms == 125.0


def test_successful_cell_timing_milliseconds():
    nb = Notebook()
    nb.add_code("print(1)")
    assert run_with_clock(nb) == [125.0]


def test_failing_cell_timing_milliseconds():
    nb = Notebook()
    nb.add_code("1 / 0")
    assert run_with_clock(nb) == [125.0]


def test_export_html_shows_human_milliseconds():
    nb = Notebook()
    nb.add_code("print('hi')")
    run_with_clock(nb)
    html = nb.export_html()
    assert "125.00ms" in html
    assert "125000.00ms" not in html
    assert "250000" not in html
