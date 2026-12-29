/* Test-only caller for the real libiperf archive. The parent supplies an AF_UNIX
 * socketpair. No socket is created, bound, connected or listened on here. */
#include <stdio.h>
#include "iperf.h"
#include "iperf_api.h"
#include <netdb.h>
#include "net.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>

static double now(void)
{
    struct timespec t;
    assert(clock_gettime(CLOCK_MONOTONIC, &t) == 0);
    return t.tv_sec + t.tv_nsec / 1e9;
}

int main(int argc, char **argv)
{
    assert(argc == 3);
    int fd = atoi(argv[1]);
    int family = 0;
    socklen_t len = sizeof(family);
    assert(getsockopt(fd, SOL_SOCKET, SO_DOMAIN, &family, &len) == 0);
    assert(family == AF_UNIX);
    char role = argv[2][0];
    assert(strchr("cspr", role));
    alarm(26);
    struct iperf_test *test = iperf_new_test();
    assert(test && iperf_defaults(test) == 0);
    iperf_set_test_role(test, role == 'c' ? 'c' : 's');
    assert(set_protocol(test, Pudp) == 0);
    test->ctrl_sck = fd;
    struct iperf_stream_result result = {0};
    struct iperf_stream sp = {0};
    sp.id = 1;
    sp.sender = role == 'c';
    sp.result = &result;
    sp.packet_count = 1251;
    result.bytes_sent = sp.sender ? 375300 : 0;
    result.bytes_received = sp.sender ? 0 : 356100;
    sp.cnt_error = sp.sender ? 0 : 64;
    sp.jitter = sp.sender ? 0 : 0.006;
    result.end_time.secs = sp.sender ? 30 : 48;
    SLIST_INSERT_HEAD(&test->streams, &sp, streams);
    char tmp[4];
    i_errno = 0;
    puts("READY");
    fflush(stdout);
    double start = now();
    int rc;
    if (role == 'p') {
        /* Only empty, stalled or invalid frames are supplied here. */
        rc = iperf_exchange_parameters(test);
    } else if (role == 'r') {
        rc = Nrecv(fd, tmp, sizeof(tmp), Ptcp, 0);
    } else {
        rc = iperf_exchange_results(test);
    }
    double elapsed = now() - start;
    printf("OUT %d %d %.6f %lld %lld %lld %lld %.6f\n", rc, i_errno, elapsed,
           (long long)result.bytes_sent, (long long)result.bytes_received,
           (long long)sp.peer_packet_count, (long long)sp.cnt_error, sp.jitter);
    SLIST_REMOVE_HEAD(&test->streams, streams);
    test->ctrl_sck = -1;
    close(fd);
    iperf_free_test(test);
    return 0;
}
