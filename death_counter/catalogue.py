from app.buttons.registry import Number, Registry, SystemFile
from death_counter import functions

buttons = Registry("death_counter")

counter = buttons.gestures(
    category="death_counter", name="set_counter",
    gestures=["single_click", "double_click", "hold"],
    inputs=[Number("value"), SystemFile("route", shared=True)],
)


def _change(route, value, operation):
    if not route or value is None:
        raise ValueError("Choose the counter file and a number")
    functions.modify_counter(route, int(value), operation)


@counter.choice("add numer", "/counter_add", format="[{route}] {value}")
def add(route=None, value=None):
    _change(route, value, "add")


@counter.choice("counter subtract", "/counter_substract", format="[{route}] {value}")
def subtract(route=None, value=None):
    _change(route, value, "substract")


@counter.choice("counter set", "/counter_set", format="[{route}] {value}")
def set_value(route=None, value=None):
    _change(route, value, "set")
