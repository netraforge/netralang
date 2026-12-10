class SourceLocationError(ValueError):
    def __init__(self, message, line, column):
        super().__init__(message)
        self.line = line
        self.column = column
        self.end_column = column + 1


def format_diagnostic(error):
    message = str(error)
    line = getattr(error, "line", None)
    column = getattr(error, "column", None)
    if line is not None and column is not None:
        return f"{message} (line {line}, column {column})"
    return message
