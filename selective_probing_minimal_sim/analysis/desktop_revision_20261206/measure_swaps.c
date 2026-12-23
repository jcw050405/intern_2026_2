/* Optional diagnostic shim for GLFW. Log completed swaps on the render thread. */
#define _GNU_SOURCE
typedef struct GLFWwindow GLFWwindow;
extern void (*glfwGetProcAddress(const char *name))(void);
extern void glfwGetFramebufferSize(GLFWwindow *, int *, int *);
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static FILE *log_file;

static long long ns(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (long long)now.tv_sec * 1000000000LL + now.tv_nsec;
}

void glfwSwapInterval(int interval) {
    void (*original)(int) = dlsym(RTLD_NEXT, "glfwSwapInterval");
    fprintf(stderr, "Measured GLFW swap interval requested: %d\n", interval);
    original(interval);
}

void glfwSwapBuffers(GLFWwindow *window) {
    void (*original)(GLFWwindow *) = dlsym(RTLD_NEXT, "glfwSwapBuffers");
    if (!log_file) {
        log_file = fopen(getenv("SWAP_LOG"), "wx");
        if (!log_file) abort();
        setvbuf(log_file, NULL, _IOLBF, 0);
        const unsigned char *(*gl_string)(unsigned int) =
            (void *)glfwGetProcAddress("glGetString");
        fprintf(stderr, "GL_VENDOR=%s; GL_RENDERER=%s; GL_VERSION=%s\n",
                gl_string(0x1F00), gl_string(0x1F01), gl_string(0x1F02));
        fprintf(log_file, "before_ns,after_ns,width,height\n");
    }
    int width, height;
    glfwGetFramebufferSize(window, &width, &height);
    long long start = ns();
    original(window);
    fprintf(log_file, "%lld,%lld,%d,%d\n", start, ns(), width, height);
}
