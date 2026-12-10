#include "netra.h"

#include <ctype.h>
#include <string.h>

static char peek(const Lexer *lexer)
{
    return *lexer->current;
}

static char peek_next(const Lexer *lexer)
{
    if (peek(lexer) == '\0') {
        return '\0';
    }
    return lexer->current[1];
}

static char advance(Lexer *lexer)
{
    return *lexer->current++;
}

static Token make_token(const Lexer *lexer, TokenType type, const char *start)
{
    Token token;
    token.type = type;
    token.start = start;
    token.length = (size_t)(lexer->current - start);
    token.line = lexer->line;
    return token;
}

static int is_identifier_start(char character)
{
    return (character >= 'a' && character <= 'z') ||
           (character >= 'A' && character <= 'Z') ||
           character == '_';
}

static int is_identifier_part(char character)
{
    return is_identifier_start(character) ||
           (character >= '0' && character <= '9');
}

static TokenType identifier_type(const char *start, size_t length)
{
    if (length == 2 && memcmp(start, "if", 2) == 0) return TOKEN_IF;
    if (length == 2 && memcmp(start, "fn", 2) == 0) return TOKEN_FN;
    if (length == 3 && memcmp(start, "let", 3) == 0) return TOKEN_LET;
    if (length == 4 && memcmp(start, "else", 4) == 0) return TOKEN_ELSE;
    if (length == 6 && memcmp(start, "return", 6) == 0) return TOKEN_RETURN;
    if (length == 5 && memcmp(start, "print", 5) == 0) return TOKEN_PRINT;
    if (length == 4 && memcmp(start, "true", 4) == 0) return TOKEN_TRUE;
    if (length == 5 && memcmp(start, "false", 5) == 0) return TOKEN_FALSE;
    return TOKEN_IDENTIFIER;
}

void lexer_init(Lexer *lexer, const char *source)
{
    lexer->source = source;
    lexer->current = source;
    lexer->line = 1;
}

Token lexer_next(Lexer *lexer)
{
    while (peek(lexer) != '\0') {
        char character = advance(lexer);
        const char *start = lexer->current - 1;

        if (character == ' ' || character == '\t' || character == '\r') {
            continue;
        }
        if (character == '\n') {
            lexer->line++;
            continue;
        }
        if (is_identifier_start(character)) {
            while (is_identifier_part(peek(lexer))) {
                advance(lexer);
            }
            Token token = make_token(lexer, TOKEN_IDENTIFIER, start);
            token.type = identifier_type(token.start, token.length);
            return token;
        }
        if (character >= '0' && character <= '9') {
            while (peek(lexer) >= '0' && peek(lexer) <= '9') {
                advance(lexer);
            }
            return make_token(lexer, TOKEN_NUMBER, start);
        }
        if (character == '"') {
            while (peek(lexer) != '"' && peek(lexer) != '\0') {
                if (peek(lexer) == '\n') {
                    Token token = make_token(lexer, TOKEN_ERROR, start);
                    lexer->line++;
                    return token;
                }
                if (peek(lexer) == '\\' && peek_next(lexer) != '\0') {
                    advance(lexer);
                }
                advance(lexer);
            }
            if (peek(lexer) == '\0') {
                return make_token(lexer, TOKEN_ERROR, start);
            }
            advance(lexer);
            return make_token(lexer, TOKEN_STRING, start);
        }

        switch (character) {
            case '(': return make_token(lexer, TOKEN_LEFT_PAREN, start);
            case ')': return make_token(lexer, TOKEN_RIGHT_PAREN, start);
            case '{': return make_token(lexer, TOKEN_LEFT_BRACE, start);
            case '}': return make_token(lexer, TOKEN_RIGHT_BRACE, start);
            case ',': return make_token(lexer, TOKEN_COMMA, start);
            case ';': return make_token(lexer, TOKEN_SEMICOLON, start);
            case '+': return make_token(lexer, TOKEN_PLUS, start);
            case '-': return make_token(lexer, TOKEN_MINUS, start);
            case '*': return make_token(lexer, TOKEN_STAR, start);
            case '/': return make_token(lexer, TOKEN_SLASH, start);
            case '=':
                return make_token(
                    lexer,
                    peek(lexer) == '=' ? (advance(lexer), TOKEN_EQUAL_EQUAL) : TOKEN_EQUAL,
                    start
                );
            case '!':
                return make_token(
                    lexer,
                    peek(lexer) == '=' ? (advance(lexer), TOKEN_BANG_EQUAL) : TOKEN_BANG,
                    start
                );
            case '<':
                return make_token(
                    lexer,
                    peek(lexer) == '=' ? (advance(lexer), TOKEN_LESS_EQUAL) : TOKEN_LESS,
                    start
                );
            case '>':
                return make_token(
                    lexer,
                    peek(lexer) == '=' ? (advance(lexer), TOKEN_GREATER_EQUAL) : TOKEN_GREATER,
                    start
                );
            default:
                return make_token(lexer, TOKEN_ERROR, start);
        }
    }
    return make_token(lexer, TOKEN_EOF, lexer->current);
}
