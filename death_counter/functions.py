import os


def modify_counter(route, value, operation):
    """Modifica el contador en el archivo según la operación: 'add', 'substract' o 'set'."""
    if not os.path.exists(route):
        with open(route, "w") as f:
            f.write("0")

    with open(route, "r") as f:
        try:
            current_value = int(f.readline().strip())
        except ValueError:
            current_value = 0

    new_value = value if operation == "set" else (current_value + value if operation == "add" else current_value - value)

    with open(route, "w") as f:
        f.write(str(new_value))

    print(f"Nuevo valor en {route}: {new_value}")
