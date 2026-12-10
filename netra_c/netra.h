#ifndef NETRALANG_NETRA_H
#define NETRALANG_NETRA_H

#include <stddef.h>
#include <stdio.h>

typedef enum {
    TOKEN_EOF,
    TOKEN_ERROR,
    TOKEN_IDENTIFIER,
    TOKEN_NUMBER,
    TOKEN_STRING,
    TOKEN_LET,
    TOKEN_FN,
    TOKEN_RETURN,
    TOKEN_IF,
    TOKEN_ELSE,
    TOKEN_PRINT,
    TOKEN_TRUE,
    TOKEN_FALSE,
    TOKEN_LEFT_PAREN,
    TOKEN_RIGHT_PAREN,
    TOKEN_LEFT_BRACE,
    TOKEN_RIGHT_BRACE,
    TOKEN_COMMA,
    TOKEN_SEMICOLON,
    TOKEN_PLUS,
    TOKEN_MINUS,
    TOKEN_STAR,
    TOKEN_SLASH,
    TOKEN_EQUAL,
    TOKEN_EQUAL_EQUAL,
    TOKEN_BANG,
    TOKEN_BANG_EQUAL,
    TOKEN_LESS,
    TOKEN_LESS_EQUAL,
    TOKEN_GREATER,
    TOKEN_GREATER_EQUAL
} TokenType;

typedef struct {
    TokenType type;
    const char *start;
    size_t length;
    size_t line;
} Token;

typedef struct {
    const char *source;
    const char *current;
    size_t line;
} Lexer;

typedef struct {
    Lexer lexer;
    Token current;
    FILE *output;
    const char *source_name;
    int failed;
} Compiler;

void lexer_init(Lexer *lexer, const char *source);
Token lexer_next(Lexer *lexer);
void compiler_init(Compiler *compiler, const char *source, const char *source_name);
int compile_program(Compiler *compiler, FILE *output);

#endif
