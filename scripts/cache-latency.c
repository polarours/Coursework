/* Pointer-chase latency probe.
 *
 * Builds a random cycle over 64-byte blocks, then walks it, timing each hop.
 * Every hop depends on the previous load, so the CPU can neither prefetch nor
 * overlap them: the measurement is the real latency of whichever level holds
 * the working set. Sweeping the working set reveals the cache boundaries.
 *
 * Timing uses rdtscp, not clock_gettime. On this machine clock_gettime had a
 * 16 ns floor and returned 3.7 ms for a 64 MiB walk that actually takes ~130 ms
 * of wall time; the TSC gives the honest number. The TSC is calibrated against
 * CLOCK_MONOTONIC over a long interval, where that clock's granularity is
 * irrelevant.
 *
 * Bounded by design: the largest working set is 64 MiB and the hop count is
 * capped, so it finishes in seconds on a laptop.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

#define LINE 64
#define MAX_HOPS 20000000L

static uint64_t rdtsc(void) {
    unsigned lo, hi;
    __asm__ __volatile__("rdtscp" : "=a"(lo), "=d"(hi)::"rcx");
    return ((uint64_t)hi << 32) | lo;
}

static double now_s(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

/* TSC ticks per second, measured over a window long enough that the clock's
 * 16 ns granularity contributes nothing. */
static double calibrate_tsc(void) {
    double t0 = now_s();
    uint64_t c0 = rdtsc();
    while (now_s() - t0 < 0.20) { /* spin */ }
    double t1 = now_s();
    uint64_t c1 = rdtsc();
    return (double)(c1 - c0) / (t1 - t0);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <working_set_KiB> [hops]\n", argv[0]);
        return 2;
    }
    size_t kib = (size_t)atol(argv[1]);
    long hops = argc > 2 ? atol(argv[2]) : 2000000;
    if (hops > MAX_HOPS) hops = MAX_HOPS;

    size_t blocks = kib * 1024 / LINE;
    if (blocks < 2) blocks = 2;

    char *mem = aligned_alloc(LINE, blocks * LINE);
    if (!mem) { perror("aligned_alloc"); return 1; }
    memset(mem, 0, blocks * LINE);

    uint32_t *order = malloc(blocks * sizeof(uint32_t));
    for (size_t i = 0; i < blocks; i++) order[i] = (uint32_t)i;
    srand(12345);
    for (size_t i = blocks - 1; i > 0; i--) {
        size_t j = (size_t)(((uint64_t)rand() << 32 | (uint32_t)rand()) % (i + 1));
        uint32_t t = order[i]; order[i] = order[j]; order[j] = t;
    }
    /* block order[i] stores the index of the next block in the cycle */
    for (size_t i = 0; i < blocks; i++)
        *(uint32_t *)(mem + (size_t)order[i] * LINE) = order[(i + 1) % blocks];

    uint32_t idx = order[0];
    for (int i = 0; i < 10000; i++) idx = *(uint32_t *)(mem + (size_t)idx * LINE);

    uint64_t c0 = rdtsc();
    for (long i = 0; i < hops; i++) {
        idx = *(uint32_t *)(mem + (size_t)idx * LINE);
        /* each iteration must wait for the previous load; the barrier keeps the
           compiler from hoisting or collapsing that dependency */
        __asm__ __volatile__("" : "+r"(idx) : : "memory");
    }
    uint64_t c1 = rdtsc();

    static double tsc_hz = 0;
    if (tsc_hz == 0) tsc_hz = calibrate_tsc();

    double cycles = (double)(c1 - c0) / (double)hops;
    printf("%zu\t%.1f\t%.1f\n", kib, cycles, cycles / tsc_hz * 1e9);

    free(order);
    free(mem);
    return 0;
}
