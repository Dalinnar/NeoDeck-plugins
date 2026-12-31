from app.buttons.registry import Registry, Select, Text
from mega_macros import functions

buttons = Registry("mega_macros")

macros = buttons.gestures(
    category="mega_macros", name="multiple_actions",
    gestures=["single_click", "hold"],
    inputs=[Text("macro_name", shared=True),
            Select("selection", options=["execute_macro", "record_macro"])],
)


@macros.choice("execute_macro", "/MM_execute_macro", format="{macro_name}")
def execute(macro_name=None):
    if not macro_name:
        raise ValueError("Give the macro a name")
    return functions.execute_macro(macro_name)


@macros.choice("record_macro", "/MM_record_macro", format="{macro_name}")
def record(macro_name=None):
    if not macro_name:
        raise ValueError("Give the macro a name")
    return functions.record_macro(macro_name)
