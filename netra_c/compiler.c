#include "netra.h"

#include <stdlib.h>
#include <string.h>

static void report_error(Compiler *compiler, size_t line, const char *message)
{
    fprintf(stderr, "%s:%lu: error: %s\n",
            compiler->source_name,
            (unsigned long)line,
            message);
    compiler->failed = 1;
}

static void advance_token(Compiler *compiler)
{
    compiler->current = lexer_next(&compiler->lexer);
    if (compiler->current.type == TOKEN_ERROR) {
        report_error(compiler, compiler->current.line, "invalid or unterminated token");
    }
}

static int match(Compiler *compiler, TokenType type)
{
    if (compiler->current.type != type) {
        return 0;
    }
    advance_token(compiler);
    return 1;
}

static int consume(Compiler *compiler, TokenType type, const char *message)
{
    if (compiler->current.type == type) {
        advance_token(compiler);
        return 1;
    }
    report_error(compiler, compiler->current.line, message);
    return 0;
}

static char *copy_token(Compiler *compiler, Token token)
{
    char *copy = (char *)malloc(token.length + 1);
    if (copy == NULL) {
        report_error(compiler, token.line, "out of memory");
        return NULL;
    }
    memcpy(copy, token.start, token.length);
    copy[token.length] = '\0';
    return copy;
}

static char *copy_identifier(Compiler *compiler, Token token)
{
    const char prefix[] = "nl_var_";
    char *identifier = copy_token(compiler, token);
    char *result;
    size_t size;

    if (identifier == NULL) {
        return NULL;
    }
    size = sizeof(prefix) + strlen(identifier);
    result = (char *)malloc(size);
    if (result == NULL) {
        free(identifier);
        report_error(compiler, token.line, "out of memory");
        return NULL;
    }
    snprintf(result, size, "%s%s", prefix, identifier);
    free(identifier);
    return result;
}

static char *format_call(Compiler *compiler, Token token, const char *name)
{
    char *argument = copy_token(compiler, token);
    char *expression;
    size_t size;

    if (argument == NULL) {
        return NULL;
    }
    size = strlen(name) + strlen(argument) + 4;
    expression = (char *)malloc(size);
    if (expression == NULL) {
        free(argument);
        report_error(compiler, token.line, "out of memory");
        return NULL;
    }
    snprintf(expression, size, "%s(%s)", name, argument);
    free(argument);
    return expression;
}

static char *format_binary_call(
    Compiler *compiler,
    size_t line,
    const char *name,
    char *left,
    char *right
)
{
    size_t size = strlen(name) + strlen(left) + strlen(right) + 5;
    char *expression = (char *)malloc(size);
    if (expression == NULL) {
        free(left);
        free(right);
        report_error(compiler, line, "out of memory");
        return NULL;
    }
    snprintf(expression, size, "%s(%s, %s)", name, left, right);
    free(left);
    free(right);
    return expression;
}

static char *parse_expression(Compiler *compiler);

static char *parse_primary(Compiler *compiler)
{
    Token token = compiler->current;
    char *expression;

    switch (token.type) {
        case TOKEN_NUMBER:
            advance_token(compiler);
            return format_call(compiler, token, "nl_number");
        case TOKEN_STRING:
            advance_token(compiler);
            return format_call(compiler, token, "nl_string");
        case TOKEN_IDENTIFIER:
            advance_token(compiler);
            return copy_identifier(compiler, token);
        case TOKEN_TRUE:
            advance_token(compiler);
            expression = (char *)malloc(sizeof("nl_bool(1)"));
            if (expression != NULL) {
                strcpy(expression, "nl_bool(1)");
            } else {
                report_error(compiler, token.line, "out of memory");
            }
            return expression;
        case TOKEN_FALSE:
            advance_token(compiler);
            expression = (char *)malloc(sizeof("nl_bool(0)"));
            if (expression != NULL) {
                strcpy(expression, "nl_bool(0)");
            } else {
                report_error(compiler, token.line, "out of memory");
            }
            return expression;
        case TOKEN_LEFT_PAREN:
            advance_token(compiler);
            expression = parse_expression(compiler);
            if (expression == NULL) {
                return NULL;
            }
            if (!consume(compiler, TOKEN_RIGHT_PAREN, "expected ')' after expression")) {
                free(expression);
                return NULL;
            }
            return expression;
        default:
            report_error(compiler, token.line, "expected an expression");
            return NULL;
    }
}

static char *parse_unary(Compiler *compiler)
{
    Token operator = compiler->current;
    const char *name;
    char *right;

    if (operator.type != TOKEN_MINUS && operator.type != TOKEN_BANG) {
        return parse_primary(compiler);
    }
    advance_token(compiler);
    right = parse_unary(compiler);
    if (right == NULL) {
        return NULL;
    }
    name = operator.type == TOKEN_MINUS ? "nl_neg" : "nl_not";
    {
        size_t size = strlen(name) + strlen(right) + 4;
        char *expression = (char *)malloc(size);
        if (expression == NULL) {
            free(right);
            report_error(compiler, operator.line, "out of memory");
            return NULL;
        }
        snprintf(expression, size, "%s(%s)", name, right);
        free(right);
        return expression;
    }
}

static char *parse_factor(Compiler *compiler)
{
    char *left = parse_unary(compiler);
    while (left != NULL &&
           (compiler->current.type == TOKEN_STAR ||
            compiler->current.type == TOKEN_SLASH)) {
        Token operator = compiler->current;
        const char *name = operator.type == TOKEN_STAR ? "nl_mul" : "nl_div";
        char *right;
        advance_token(compiler);
        right = parse_unary(compiler);
        if (right == NULL) {
            free(left);
            return NULL;
        }
        left = format_binary_call(compiler, operator.line, name, left, right);
    }
    return left;
}

static char *parse_term(Compiler *compiler)
{
    char *left = parse_factor(compiler);
    while (left != NULL &&
           (compiler->current.type == TOKEN_PLUS ||
            compiler->current.type == TOKEN_MINUS)) {
        Token operator = compiler->current;
        const char *name = operator.type == TOKEN_PLUS ? "nl_add" : "nl_sub";
        char *right;
        advance_token(compiler);
        right = parse_factor(compiler);
        if (right == NULL) {
            free(left);
            return NULL;
        }
        left = format_binary_call(compiler, operator.line, name, left, right);
    }
    return left;
}

static char *parse_comparison(Compiler *compiler)
{
    char *left = parse_term(compiler);
    while (left != NULL &&
           (compiler->current.type == TOKEN_LESS ||
            compiler->current.type == TOKEN_LESS_EQUAL ||
            compiler->current.type == TOKEN_GREATER ||
            compiler->current.type == TOKEN_GREATER_EQUAL)) {
        Token operator = compiler->current;
        const char *name;
        char *right;
        switch (operator.type) {
            case TOKEN_LESS: name = "nl_less"; break;
            case TOKEN_LESS_EQUAL: name = "nl_less_equal"; break;
            case TOKEN_GREATER: name = "nl_greater"; break;
            default: name = "nl_greater_equal"; break;
        }
        advance_token(compiler);
        right = parse_term(compiler);
        if (right == NULL) {
            free(left);
            return NULL;
        }
        left = format_binary_call(compiler, operator.line, name, left, right);
    }
    return left;
}

static char *parse_equality(Compiler *compiler)
{
    char *left = parse_comparison(compiler);
    while (left != NULL &&
           (compiler->current.type == TOKEN_EQUAL_EQUAL ||
            compiler->current.type == TOKEN_BANG_EQUAL)) {
        Token operator = compiler->current;
        const char *name = operator.type == TOKEN_EQUAL_EQUAL ? "nl_equal" : "nl_not_equal";
        char *right;
        advance_token(compiler);
        right = parse_comparison(compiler);
        if (right == NULL) {
            free(left);
            return NULL;
        }
        left = format_binary_call(compiler, operator.line, name, left, right);
    }
    return left;
}

static char *parse_expression(Compiler *compiler)
{
    return parse_equality(compiler);
}

static void parse_statement(Compiler *compiler);

static void parse_block(Compiler *compiler)
{
    if (!consume(compiler, TOKEN_LEFT_BRACE, "expected '{' to begin block")) {
        return;
    }
    fputs("{\n", compiler->output);
    while (compiler->current.type != TOKEN_RIGHT_BRACE &&
           compiler->current.type != TOKEN_EOF &&
           !compiler->failed) {
        parse_statement(compiler);
    }
    consume(compiler, TOKEN_RIGHT_BRACE, "expected '}' after block");
    fputs("}\n", compiler->output);
}

static void parse_if_statement(Compiler *compiler)
{
    char *condition;
    advance_token(compiler);
    condition = parse_expression(compiler);
    if (condition == NULL) {
        return;
    }
    fputs("if (nl_truth(", compiler->output);
    fputs(condition, compiler->output);
    fputs(")) ", compiler->output);
    free(condition);
    parse_block(compiler);
    if (!compiler->failed && match(compiler, TOKEN_ELSE)) {
        fputs("else ", compiler->output);
        parse_block(compiler);
    }
}

static void parse_statement(Compiler *compiler)
{
    Token token = compiler->current;

    switch (token.type) {
        case TOKEN_LET: {
            Token name;
            char *identifier;
            char *value;
            advance_token(compiler);
            name = compiler->current;
            if (!consume(compiler, TOKEN_IDENTIFIER, "expected variable name after 'let'")) {
                return;
            }
            identifier = copy_identifier(compiler, name);
            if (identifier == NULL) {
                return;
            }
            if (!consume(compiler, TOKEN_EQUAL, "expected '=' after variable name")) {
                free(identifier);
                return;
            }
            value = parse_expression(compiler);
            if (value == NULL) {
                free(identifier);
                return;
            }
            fprintf(compiler->output, "Value %s = %s;\n", identifier, value);
            free(identifier);
            free(value);
            match(compiler, TOKEN_SEMICOLON);
            return;
        }
        case TOKEN_PRINT: {
            char *value;
            advance_token(compiler);
            if (!consume(compiler, TOKEN_LEFT_PAREN, "expected '(' after 'print'")) {
                return;
            }
            value = parse_expression(compiler);
            if (value == NULL) {
                return;
            }
            if (!consume(compiler, TOKEN_RIGHT_PAREN, "expected ')' after print value")) {
                free(value);
                return;
            }
            fprintf(compiler->output, "nl_print(%s);\n", value);
            free(value);
            match(compiler, TOKEN_SEMICOLON);
            return;
        }
        case TOKEN_IF:
            parse_if_statement(compiler);
            return;
        case TOKEN_FN:
        case TOKEN_RETURN:
            report_error(
                compiler,
                token.line,
                "functions and return are not supported by the native prototype"
            );
            return;
        case TOKEN_EOF:
            return;
        default: {
            char *value = parse_expression(compiler);
            if (value == NULL) {
                return;
            }
            fprintf(compiler->output, "(void)(%s);\n", value);
            free(value);
            match(compiler, TOKEN_SEMICOLON);
            return;
        }
    }
}

static void write_runtime(FILE *output)
{
    fputs(
        "#include <stdio.h>\n"
        "#include <stdlib.h>\n"
        "#include <string.h>\n"
        "typedef struct { int kind; double number; const char *string; int boolean; } Value;\n"
        "enum { NL_NUMBER, NL_STRING, NL_BOOL };\n"
        "static Value nl_number(double x) { Value v = {NL_NUMBER, x, NULL, 0}; return v; }\n"
        "static Value nl_string(const char *x) { Value v = {NL_STRING, 0, x, 0}; return v; }\n"
        "static Value nl_bool(int x) { Value v = {NL_BOOL, 0, NULL, x != 0}; return v; }\n"
        "static double nl_numeric(Value v) { return v.kind == NL_BOOL ? (double)v.boolean : v.number; }\n"
        "static int nl_truth(Value v) { return v.kind == NL_STRING ? v.string[0] != '\\0' : nl_numeric(v) != 0; }\n"
        "static Value nl_add(Value a, Value b) {\n"
        "  if (a.kind == NL_STRING && b.kind == NL_STRING) {\n"
        "    size_t n = strlen(a.string) + strlen(b.string) + 1;\n"
        "    char *s = (char *)malloc(n);\n"
        "    if (!s) { fputs(\"out of memory\\n\", stderr); exit(EXIT_FAILURE); }\n"
        "    strcpy(s, a.string); strcat(s, b.string); return nl_string(s);\n"
        "  }\n"
        "  return nl_number(nl_numeric(a) + nl_numeric(b));\n"
        "}\n"
        "static Value nl_sub(Value a, Value b) { return nl_number(nl_numeric(a) - nl_numeric(b)); }\n"
        "static Value nl_mul(Value a, Value b) { return nl_number(nl_numeric(a) * nl_numeric(b)); }\n"
        "static Value nl_div(Value a, Value b) {\n"
        "  double d = nl_numeric(b);\n"
        "  if (d == 0) { fputs(\"division by zero\\n\", stderr); exit(EXIT_FAILURE); }\n"
        "  return nl_number(nl_numeric(a) / d);\n"
        "}\n"
        "static Value nl_neg(Value a) { return nl_number(-nl_numeric(a)); }\n"
        "static Value nl_not(Value a) { return nl_bool(!nl_truth(a)); }\n"
        "static Value nl_less(Value a, Value b) { return nl_bool(nl_numeric(a) < nl_numeric(b)); }\n"
        "static Value nl_less_equal(Value a, Value b) { return nl_bool(nl_numeric(a) <= nl_numeric(b)); }\n"
        "static Value nl_greater(Value a, Value b) { return nl_bool(nl_numeric(a) > nl_numeric(b)); }\n"
        "static Value nl_greater_equal(Value a, Value b) { return nl_bool(nl_numeric(a) >= nl_numeric(b)); }\n"
        "static Value nl_equal(Value a, Value b) {\n"
        "  if (a.kind == NL_STRING && b.kind == NL_STRING) return nl_bool(strcmp(a.string, b.string) == 0);\n"
        "  return nl_bool(nl_numeric(a) == nl_numeric(b));\n"
        "}\n"
        "static Value nl_not_equal(Value a, Value b) { return nl_bool(!nl_truth(nl_equal(a, b))); }\n"
        "static void nl_print(Value v) {\n"
        "  if (v.kind == NL_STRING) printf(\"%s\\n\", v.string);\n"
        "  else if (v.kind == NL_BOOL) puts(v.boolean ? \"true\" : \"false\");\n"
        "  else printf(\"%.15g\\n\", v.number);\n"
        "}\n"
        "int main(void) {\n",
        output
    );
}

void compiler_init(Compiler *compiler, const char *source, const char *source_name)
{
    compiler->source_name = source_name;
    compiler->output = NULL;
    compiler->failed = 0;
    lexer_init(&compiler->lexer, source);
    advance_token(compiler);
}

int compile_program(Compiler *compiler, FILE *output)
{
    compiler->output = output;
    write_runtime(output);
    while (compiler->current.type != TOKEN_EOF && !compiler->failed) {
        parse_statement(compiler);
    }
    fputs("  return 0;\n}\n", output);
    if (ferror(output)) {
        report_error(compiler, compiler->current.line, "failed to write generated C source");
    }
    return compiler->failed ? 0 : 1;
}
