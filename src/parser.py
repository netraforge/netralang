import json

from src.errors import SourceLocationError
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


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.index = 0

    def current(self):
        return self.tokens[self.index]

    def peek(self):
        return self.tokens[self.index + 1]

    def advance(self):
        token = self.current()
        if token[0] != "EOF":
            self.index += 1
        return token

    def expect(self, kind, value=None):
        token = self.current()
        if token[0] != kind:
            self._raise_at(f"Expected {kind}, got {token[:2]}", token)
        if value is not None and token[1] != value:
            self._raise_at(f"Expected {value}, got {token[:2]}", token)
        self.advance()
        return token

    @staticmethod
    def _raise_at(message, token):
        line = token[2] if len(token) > 2 else 1
        column = token[3] if len(token) > 3 else 1
        raise SourceLocationError(message, line, column)

    @staticmethod
    def _locate(node, token):
        if len(token) > 3:
            node.line = token[2]
            node.column = token[3]
        return node

    def parse_program(self):
        statements = []
        while self.current()[0] != "EOF":
            statement = self.parse_statement()
            if statement is not None:
                statements.append(statement)
        return Program(statements)

    def parse_statement(self):
        token = self.current()
        if token[0] == "KEYWORD" and token[1] == "let":
            return self.parse_let_statement()
        if token[0] == "KEYWORD" and token[1] == "return":
            return self.parse_return_statement()
        if token[0] == "KEYWORD" and token[1] == "fn":
            return self.parse_function_statement()
        if token[0] == "KEYWORD" and token[1] == "if":
            return self.parse_if_expression_statement()
        return self.parse_expression_statement()

    def parse_let_statement(self):
        start = self.expect("KEYWORD", "let")
        name = self.expect("IDENT")[1]
        self.expect("OPERATOR", "=")
        value = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return self._locate(LetStatement(name, value), start)

    def parse_return_statement(self):
        start = self.expect("KEYWORD", "return")
        value = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return self._locate(ReturnStatement(value), start)

    def parse_function_statement(self):
        start = self.expect("KEYWORD", "fn")
        name = self.expect("IDENT")[1]
        self.expect("OPERATOR", "(")
        params = []
        if self.current()[0] != "OPERATOR" or self.current()[1] != ")":
            while True:
                params.append(self.expect("IDENT")[1])
                if self.current()[0] == "OPERATOR" and self.current()[1] == ",":
                    self.advance()
                    continue
                break
        self.expect("OPERATOR", ")")
        body = self.parse_block_statement()
        return self._locate(FunctionLiteral(name, params, body), start)

    def parse_if_expression_statement(self):
        start = self.expect("KEYWORD", "if")
        condition = self.parse_expression()
        consequence = self.parse_block_statement()
        alternative = None
        if self.current()[0] == "KEYWORD" and self.current()[1] == "else":
            self.advance()
            alternative = self.parse_block_statement()
        return self._locate(
            IfExpression(condition, consequence, alternative),
            start,
        )

    def parse_block_statement(self):
        start = self.expect("OPERATOR", "{")
        statements = []
        while self.current()[0] != "EOF" and not (self.current()[0] == "OPERATOR" and self.current()[1] == "}"):
            stmt = self.parse_statement()
            if stmt is not None:
                statements.append(stmt)
        self.expect("OPERATOR", "}")
        return self._locate(BlockStatement(statements), start)

    def parse_expression_statement(self):
        start = self.current()
        expr = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return self._locate(ExpressionStatement(expr), start)

    def parse_expression(self):
        return self.parse_equality()

    def parse_equality(self):
        left = self.parse_comparison()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("==", "!="):
            operator = self.advance()
            op = operator[1]
            right = self.parse_comparison()
            left = self._locate(InfixExpression(left, op, right), operator)
        return left

    def parse_comparison(self):
        left = self.parse_term()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("<", ">", "<=", ">="):
            operator = self.advance()
            op = operator[1]
            right = self.parse_term()
            left = self._locate(InfixExpression(left, op, right), operator)
        return left

    def parse_term(self):
        left = self.parse_factor()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("+", "-"):
            operator = self.advance()
            op = operator[1]
            right = self.parse_factor()
            left = self._locate(InfixExpression(left, op, right), operator)
        return left

    def parse_factor(self):
        left = self.parse_unary()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("*", "/"):
            operator = self.advance()
            op = operator[1]
            right = self.parse_unary()
            left = self._locate(InfixExpression(left, op, right), operator)
        return left

    def parse_unary(self):
        if self.current()[0] == "OPERATOR" and self.current()[1] in ("-", "!"):
            operator = self.advance()
            return self._locate(
                PrefixExpression(operator[1], self.parse_unary()),
                operator,
            )
        return self.parse_call()

    def parse_call(self):
        expr = self.parse_primary()
        while self.current()[0] == "OPERATOR" and self.current()[1] == "(":
            opening = self.advance()
            args = []
            if self.current()[0] != "OPERATOR" or self.current()[1] != ")":
                while True:
                    args.append(self.parse_expression())
                    if self.current()[0] == "OPERATOR" and self.current()[1] == ",":
                        self.advance()
                        continue
                    break
            self.expect("OPERATOR", ")")
            expr = self._locate(CallExpression(expr, args), opening)
        return expr

    def parse_primary(self):
        token = self.current()
        if token[0] == "NUMBER":
            self.advance()
            return self._locate(IntegerLiteral(int(token[1])), token)
        if token[0] == "STRING":
            self.advance()
            try:
                value = json.loads(token[1])
            except json.JSONDecodeError as exc:
                self._raise_at(f"Invalid string literal: {exc.msg}", token)
            return self._locate(StringLiteral(value), token)
        if token[0] == "KEYWORD" and token[1] in ("true", "false"):
            self.advance()
            return self._locate(BooleanLiteral(token[1] == "true"), token)
        if token[0] == "IDENT":
            self.advance()
            return self._locate(Identifier(token[1]), token)
        if token[0] == "OPERATOR" and token[1] == "(":
            self.advance()
            expr = self.parse_expression()
            self.expect("OPERATOR", ")")
            return expr
        self._raise_at(f"Unexpected token: {token[:2]}", token)
