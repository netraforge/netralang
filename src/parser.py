import json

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
            raise ValueError(f"Expected {kind}, got {token}")
        if value is not None and token[1] != value:
            raise ValueError(f"Expected {value}, got {token}")
        self.advance()
        return token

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
        self.expect("KEYWORD", "let")
        name = self.expect("IDENT")[1]
        self.expect("OPERATOR", "=")
        value = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return LetStatement(name, value)

    def parse_return_statement(self):
        self.expect("KEYWORD", "return")
        value = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return ReturnStatement(value)

    def parse_function_statement(self):
        self.expect("KEYWORD", "fn")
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
        return FunctionLiteral(name, params, body)

    def parse_if_expression_statement(self):
        self.expect("KEYWORD", "if")
        condition = self.parse_expression()
        consequence = self.parse_block_statement()
        alternative = None
        if self.current()[0] == "KEYWORD" and self.current()[1] == "else":
            self.advance()
            alternative = self.parse_block_statement()
        return IfExpression(condition, consequence, alternative)

    def parse_block_statement(self):
        self.expect("OPERATOR", "{")
        statements = []
        while self.current()[0] != "EOF" and not (self.current()[0] == "OPERATOR" and self.current()[1] == "}"):
            stmt = self.parse_statement()
            if stmt is not None:
                statements.append(stmt)
        self.expect("OPERATOR", "}")
        return BlockStatement(statements)

    def parse_expression_statement(self):
        expr = self.parse_expression()
        if self.current()[0] == "OPERATOR" and self.current()[1] == ";":
            self.advance()
        return ExpressionStatement(expr)

    def parse_expression(self):
        return self.parse_equality()

    def parse_equality(self):
        left = self.parse_comparison()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("==", "!="):
            op = self.advance()[1]
            right = self.parse_comparison()
            left = InfixExpression(left, op, right)
        return left

    def parse_comparison(self):
        left = self.parse_term()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("<", ">", "<=", ">="):
            op = self.advance()[1]
            right = self.parse_term()
            left = InfixExpression(left, op, right)
        return left

    def parse_term(self):
        left = self.parse_factor()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("+", "-"):
            op = self.advance()[1]
            right = self.parse_factor()
            left = InfixExpression(left, op, right)
        return left

    def parse_factor(self):
        left = self.parse_unary()
        while self.current()[0] == "OPERATOR" and self.current()[1] in ("*", "/"):
            op = self.advance()[1]
            right = self.parse_unary()
            left = InfixExpression(left, op, right)
        return left

    def parse_unary(self):
        if self.current()[0] == "OPERATOR" and self.current()[1] in ("-", "!"):
            op = self.advance()[1]
            return PrefixExpression(op, self.parse_unary())
        return self.parse_call()

    def parse_call(self):
        expr = self.parse_primary()
        while self.current()[0] == "OPERATOR" and self.current()[1] == "(":
            self.advance()
            args = []
            if self.current()[0] != "OPERATOR" or self.current()[1] != ")":
                while True:
                    args.append(self.parse_expression())
                    if self.current()[0] == "OPERATOR" and self.current()[1] == ",":
                        self.advance()
                        continue
                    break
            self.expect("OPERATOR", ")")
            expr = CallExpression(expr, args)
        return expr

    def parse_primary(self):
        token = self.current()
        if token[0] == "NUMBER":
            self.advance()
            return IntegerLiteral(int(token[1]))
        if token[0] == "STRING":
            self.advance()
            return StringLiteral(json.loads(token[1]))
        if token[0] == "KEYWORD" and token[1] in ("true", "false"):
            self.advance()
            return BooleanLiteral(token[1] == "true")
        if token[0] == "IDENT":
            self.advance()
            return Identifier(token[1])
        if token[0] == "OPERATOR" and token[1] == "(":
            self.advance()
            expr = self.parse_expression()
            self.expect("OPERATOR", ")")
            return expr
        raise ValueError(f"Unexpected token: {token}")
