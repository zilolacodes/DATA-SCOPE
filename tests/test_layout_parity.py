"""Switching theme must only recolour: the shell geometry is the same in both."""
import re
from styles.themes import dark, light
import inspect


def _src(mod):
    return inspect.getsource(mod)


def test_dark_does_not_unfix_the_header():
    src = _src(dark)
    for block in re.findall(r"([^{}]*)\{\{[^{}]*position:\s*relative", src):
        assert 'stHeader' not in block, "position:relative on stHeader pushes the page 60px down"


def test_shared_geometry_blocks_are_identical():
    def geom(src):
        start = src.index("/* Header mode toggle: geometry is identical")
        end = src.index("/* Data presentation: section sub-heads")
        return src[start:end]
    assert geom(_src(dark)) == geom(_src(light))


def test_dark_has_coordinate_readout():
    from styles.themes import dark_fx
    assert '"X " + lx + "  Y " + ly' in _src(dark_fx)
