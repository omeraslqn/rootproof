/* Test clock: shifts the wall clock seen by one child process.
 * Loaded with DYLD_INSERT_LIBRARIES. TEST_CLOCK_START is a unix timestamp; the
 * clock starts there and then runs at normal speed. Monotonic time, and
 * therefore timers, are untouched. libc time() is NOT shifted, although the
 * Vikunja binaries import it. The system clock is never changed. */
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>

static time_t offset;

__attribute__((constructor)) static void init(void) {
    const char *start = getenv("TEST_CLOCK_START");
    if (start) offset = (time_t)atoll(start) - time(NULL);
}

static int shifted_clock_gettime(clockid_t id, struct timespec *ts) {
    int rc = clock_gettime(id, ts);
    if (rc == 0 && id == CLOCK_REALTIME) ts->tv_sec += offset;
    return rc;
}

static int shifted_gettimeofday(struct timeval *tv, void *tz) {
    int rc = gettimeofday(tv, tz);
    if (rc == 0 && tv) tv->tv_sec += offset;
    return rc;
}

#define INTERPOSE(new, old)                                              \
    __attribute__((used, section("__DATA,__interpose"))) static struct { \
        const void *a, *b;                                               \
    } interpose_##old = {(const void *)new, (const void *)old};

INTERPOSE(shifted_clock_gettime, clock_gettime)
INTERPOSE(shifted_gettimeofday, gettimeofday)
