class Node:
    pass


class Program(Node):
    def __init__(self, statements):
        self.statements = statements


class LetStatement(Node):
    def __init__(self, name, value):
        self.name = name
        self.value = value


class ReturnStatement(Node):
    def __init__(self, value):
        self.value = value


class ExpressionStatement(Node):
    def __init__(self, expression):
        self.expression = expression


class IntegerLiteral(Node):
    def __init__(self, value):
        self.value = value


class StringLiteral(Node):
    def __init__(self, value):
        self.value = value


class BooleanLiteral(Node):
    def __init__(self, value):
        self.value = value


class Identifier(Node):
    def __init__(self, value):
        self.value = value


class FunctionLiteral(Node):
    def __init__(self, name, params, body):
        self.name = name
        self.params = params
        self.body = body


class CallExpression(Node):
    def __init__(self, function, args):
        self.function = function
        self.args = args


class IfExpression(Node):
    def __init__(self, condition, consequence, alternative=None):
        self.condition = condition
        self.consequence = consequence
        self.alternative = alternative


class BlockStatement(Node):
    def __init__(self, statements):
        self.statements = statements


class InfixExpression(Node):
    def __init__(self, left, operator, right):
        self.left = left
        self.operator = operator
        self.right = right


class PrefixExpression(Node):
    def __init__(self, operator, right):
        self.operator = operator
        self.right = right
