"""Stateless evaluation of a single legacy habitat graph tick."""
from mojum_core.executor import Executor
from mojum_core.graph import GraphError

from .legacy_sim import HANDLERS, PORTS


def evaluate_fixture_tick(graph, tick, dt_ns):
    """Evaluate the six stateless fixture handlers at one logical tick."""
    if type(tick) is not int or tick < 0:
        raise GraphError("Invalid fixture tick")
    executor = Executor(graph, ports=PORTS, handlers=HANDLERS, dt_ns=dt_ns)
    return executor._evaluate(tick)["outputs"]
