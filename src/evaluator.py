from src.ast import (
    BlockStatement,
    BooleanLiteral,
    CallExpression,
    ExpressionStatement,
    FunctionLiteral,
    Identifier,
    IfExpression,
    InfixExpression,
    IntegerLiteral,
    LetStatement,
    PrefixExpression,
    Program,
    ReturnStatement,
    StringLiteral,
)
from src.errors import SourceLocationError


class Environment:
    def __init__(self, outer=None):
        self.outer = outer
        if outer is None:
            from src.runtime.builtins import BUILTINS

            self.values = dict(BUILTINS)
        else:
            self.values = {}

    def set(self, name, value):
        self.values[name] = value

    def get(self, name):
        if name in self.values:
            return self.values[name]
        if self.outer is not None:
            return self.outer.get(name)
        raise NameError(f"Undefined variable: {name}")


class ReturnValue:
    def __init__(self, value, source_node=None):
        self.value = value
        self.source_node = source_node


class NetraFunction:
    def __init__(self, name, params, body, env):
        self.name = name
        self.params = params
        self.body = body
        self.env = env

    def call(self, args):
        if len(args) != len(self.params):
            raise TypeError(
                f"Function {self.name} expected {len(self.params)} arguments, got {len(args)}"
            )
        local_env = Environment(self.env)
        for i, param in enumerate(self.params):
            local_env.set(param, args[i])
        result = evaluate_block(self.body, local_env)
        if isinstance(result, ReturnValue):
            return result.value
        return result


class Evaluator:
    def evaluate(self, node, env):
        try:
            return self._evaluate(node, env)
        except (NameError, TypeError, ValueError, ZeroDivisionError) as exc:
            if not hasattr(exc, "line") and hasattr(node, "line"):
                exc.line = node.line
                exc.column = node.column
                exc.end_column = node.column + 1
            raise

    def _evaluate(self, node, env):
        if isinstance(node, Program):
            result = None
            for statement in node.statements:
                result = self.evaluate(statement, env)
                if isinstance(result, ReturnValue):
                    break
            return result

        if isinstance(node, ExpressionStatement):
            return self.evaluate(node.expression, env)

        if isinstance(node, LetStatement):
            value = self.evaluate(node.value, env)
            env.set(node.name, value)
            return value

        if isinstance(node, ReturnStatement):
            return ReturnValue(self.evaluate(node.value, env), node)

        if isinstance(node, IntegerLiteral):
            return node.value

        if isinstance(node, StringLiteral):
            return node.value

        if isinstance(node, BooleanLiteral):
            return node.value

        if isinstance(node, Identifier):
            return env.get(node.value)

        if isinstance(node, FunctionLiteral):
            fn_obj = NetraFunction(node.name, node.params, node.body, env)
            if node.name is not None:
                env.set(node.name, fn_obj)
            return fn_obj

        if isinstance(node, CallExpression):
            function = self.evaluate(node.function, env)
            args = [self.evaluate(arg, env) for arg in node.args]
            if isinstance(function, NetraFunction):
                return function.call(args)
            if callable(function):
                return function(*args)
            raise TypeError("Call target is not a function")

        if isinstance(node, BlockStatement):
            return evaluate_block(node, Environment(env))

        if isinstance(node, IfExpression):
            condition = self.evaluate(node.condition, env)
            if condition:
                return self.evaluate(node.consequence, env)
            if node.alternative is not None:
                return self.evaluate(node.alternative, env)
            return None

        if isinstance(node, InfixExpression):
            left = self.evaluate(node.left, env)
            right = self.evaluate(node.right, env)
            if node.operator == "+":
                return left + right
            if node.operator == "-":
                return left - right
            if node.operator == "*":
                return left * right
            if node.operator == "/":
                return left / right
            if node.operator == "<":
                return left < right
            if node.operator == ">":
                return left > right
            if node.operator == "<=":
                return left <= right
            if node.operator == ">=":
                return left >= right
            if node.operator == "==":
                return left == right
            if node.operator == "!=":
                return left != right
            raise ValueError(f"Unsupported operator: {node.operator}")

        if isinstance(node, PrefixExpression):
            right = self.evaluate(node.right, env)
            if node.operator == "-":
                return -right
            if node.operator == "!":
                return not right
            raise ValueError(f"Unsupported prefix operator: {node.operator}")

        raise TypeError(f"Unknown node type: {type(node).__name__}")


def evaluate_block(block, env):
    result = None
    for statement in block.statements:
        result = Evaluator().evaluate(statement, env)
        if isinstance(result, ReturnValue):
            break
    return result


def interpret(source, keywords=None):
    from src.lexer import tokenize_with_locations
    from src.parser import Parser

    tokens = tokenize_with_locations(source, keywords=keywords)
    parser = Parser(tokens)
    program = parser.parse_program()
    env = Environment()
    result = Evaluator().evaluate(program, env)
    if isinstance(result, ReturnValue):
        error = SyntaxError("return outside a function")
        if result.source_node is not None and hasattr(result.source_node, "line"):
            error.line = result.source_node.line
            error.column = result.source_node.column
            error.end_column = error.column + 1
        raise error
    return result
