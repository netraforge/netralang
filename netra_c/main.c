#include "netra.h"

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <process.h>
#include <stdint.h>
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#define PATH_CAPACITY 4096

static char *read_file(const char *path)
{
    FILE *file = fopen(path, "rb");
    long length;
    char *buffer;
    size_t read_length;

    if (file == NULL) {
        fprintf(stderr, "Could not open source file '%s': %s\n", path, strerror(errno));
        return NULL;
    }
    if (fseek(file, 0, SEEK_END) != 0 || (length = ftell(file)) < 0 ||
        fseek(file, 0, SEEK_SET) != 0) {
        fprintf(stderr, "Could not read source file '%s'.\n", path);
        fclose(file);
        return NULL;
    }
    buffer = (char *)malloc((size_t)length + 1);
    if (buffer == NULL) {
        fprintf(stderr, "Not enough memory to read '%s'.\n", path);
        fclose(file);
        return NULL;
    }
    read_length = fread(buffer, 1, (size_t)length, file);
    if (read_length != (size_t)length || ferror(file)) {
        fprintf(stderr, "Could not read source file '%s'.\n", path);
        free(buffer);
        fclose(file);
        return NULL;
    }
    buffer[read_length] = '\0';
    if (fclose(file) != 0) {
        fprintf(stderr, "Could not close source file '%s'.\n", path);
        free(buffer);
        return NULL;
    }
    return buffer;
}

static int make_default_path(
    const char *input_path,
    const char *extension,
    char *output,
    size_t output_capacity
)
{
    const char *basename = input_path;
    const char *slash = strrchr(input_path, '/');
    const char *backslash = strrchr(input_path, '\\');
    const char *dot;
    size_t basename_length;
    int written;

    if (slash != NULL && slash + 1 > basename) basename = slash + 1;
    if (backslash != NULL && backslash + 1 > basename) basename = backslash + 1;
    dot = strrchr(basename, '.');
    basename_length = dot == NULL ? strlen(basename) : (size_t)(dot - basename);
    written = snprintf(
        output,
        output_capacity,
        "%.*s%s",
        (int)basename_length,
        basename,
        extension
    );
    return written >= 0 && (size_t)written < output_capacity;
}

static int invoke_gcc(const char *c_path, const char *binary_path)
{
#ifdef _WIN32
    const char *arguments[] = {
        "gcc", c_path, "-std=c99", "-O2", "-o", binary_path, NULL
    };
    intptr_t status = _spawnvp(_P_WAIT, "gcc", arguments);
    if (status == -1) {
        fprintf(stderr, "Could not start gcc: %s\n", strerror(errno));
        return -1;
    }
    return (int)status;
#else
    pid_t child = fork();
    int status;
    if (child < 0) {
        perror("Could not start gcc");
        return -1;
    }
    if (child == 0) {
        char *const arguments[] = {
            "gcc",
            (char *)c_path,
            "-std=c99",
            "-O2",
            "-o",
            (char *)binary_path,
            NULL
        };
        execvp("gcc", arguments);
        perror("Could not start gcc");
        _exit(127);
    }
    while (waitpid(child, &status, 0) < 0) {
        if (errno != EINTR) {
            perror("Could not wait for gcc");
            return -1;
        }
    }
    return WIFEXITED(status) ? WEXITSTATUS(status) : -1;
#endif
}

static void print_usage(const char *program)
{
    fprintf(stderr, "Usage: %s <source.nt> [-o output] [--emit-c]\n", program);
}

int main(int argc, char **argv)
{
    const char *input_path = NULL;
    const char *requested_output = NULL;
    char default_output[PATH_CAPACITY];
    char c_path[PATH_CAPACITY];
    char binary_path[PATH_CAPACITY];
    const char *output_path;
    char *source;
    FILE *generated;
    Compiler compiler;
    int emit_c = 0;
    int index;
    int status;

    for (index = 1; index < argc; index++) {
        if (strcmp(argv[index], "--emit-c") == 0) {
            emit_c = 1;
        } else if (strcmp(argv[index], "-o") == 0) {
            if (index + 1 >= argc) {
                print_usage(argv[0]);
                return 2;
            }
            requested_output = argv[++index];
        } else if (argv[index][0] == '-') {
            fprintf(stderr, "Unknown option: %s\n", argv[index]);
            print_usage(argv[0]);
            return 2;
        } else if (input_path == NULL) {
            input_path = argv[index];
        } else {
            fprintf(stderr, "Only one source file can be compiled at a time.\n");
            print_usage(argv[0]);
            return 2;
        }
    }
    if (input_path == NULL) {
        print_usage(argv[0]);
        return 2;
    }

    if (requested_output != NULL) {
        output_path = requested_output;
    } else if (!make_default_path(
                   input_path,
                   emit_c ? ".c" : ".exe",
                   default_output,
                   sizeof(default_output))) {
        fprintf(stderr, "Output path is too long.\n");
        return 2;
    } else {
        output_path = default_output;
    }

    if (emit_c) {
        if (snprintf(c_path, sizeof(c_path), "%s", output_path) >= (int)sizeof(c_path)) {
            fprintf(stderr, "Output path is too long.\n");
            return 2;
        }
    } else {
        if (snprintf(c_path, sizeof(c_path), "%s.c", output_path) >= (int)sizeof(c_path)) {
            fprintf(stderr, "Generated C path is too long.\n");
            return 2;
        }
        if (snprintf(binary_path, sizeof(binary_path), "%s", output_path) >= (int)sizeof(binary_path)) {
            fprintf(stderr, "Binary output path is too long.\n");
            return 2;
        }
    }

    source = read_file(input_path);
    if (source == NULL) {
        return 1;
    }
    generated = fopen(c_path, "wb");
    if (generated == NULL) {
        fprintf(stderr, "Could not create '%s': %s\n", c_path, strerror(errno));
        free(source);
        return 1;
    }

    compiler_init(&compiler, source, input_path);
    status = compile_program(&compiler, generated) ? 0 : 1;
    free(source);
    if (fclose(generated) != 0) {
        fprintf(stderr, "Could not close generated source '%s'.\n", c_path);
        return 1;
    }
    if (status != 0) {
        remove(c_path);
        return status;
    }
    if (emit_c) {
        printf("Generated C source: %s\n", c_path);
        return 0;
    }

    status = invoke_gcc(c_path, binary_path);
    if (status != 0) {
        fprintf(stderr, "gcc failed; generated source was kept at '%s'.\n", c_path);
        return status < 0 ? 1 : status;
    }
    if (remove(c_path) != 0) {
        fprintf(stderr, "Warning: could not remove temporary source '%s'.\n", c_path);
    }
    printf("Built native program: %s\n", binary_path);
    return 0;
}
