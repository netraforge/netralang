def print_builtin(value):
    print(value)
    return value


BUILTINS = {
    "print": print_builtin,
}
