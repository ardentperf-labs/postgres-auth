#include <libpq-fe.h>
#include <apr_reslist.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static PGconn *open_connection(char *fn, char *dsn, int n, char **fields) {
    const char *keys[32] = {"dbname", NULL}, *values[32] = {dsn, NULL};
    if (!strcmp(fn,"PQsetdbLogin") && n==3)
        return PQsetdbLogin(fields[0],fields[1],NULL,NULL,dsn,*fields[2]?fields[2]:NULL,NULL);
    if (n > 62 || n % 2) exit(2);
    for (int i=0; i<n; i+=2) {
        keys[i/2] = fields[i];
        values[i/2] = fields[i+1];
    }
    if (!strcmp(fn, "PQconnectdb")) return PQconnectdb(dsn);
    if (!strcmp(fn, "PQsetdbLogin")) return PQsetdbLogin(NULL,NULL,NULL,NULL,dsn,NULL,NULL);
    if (!strcmp(fn, "PQconnectdbParams")) return PQconnectdbParams(keys,values,!n);
    PGconn *c = !strcmp(fn,"PQconnectStart") ? PQconnectStart(dsn) :
        PQconnectStartParams(keys,values,!n);
    if (!c) exit(3);
    PostgresPollingStatusType state = PGRES_POLLING_WRITING;
    while (state == PGRES_POLLING_WRITING || state == PGRES_POLLING_READING) {
        struct pollfd fd = {PQsocket(c), state == PGRES_POLLING_WRITING ? POLLOUT : POLLIN, 0};
        if (poll(&fd,1,5000) <= 0) exit(4);
        state = PQconnectPoll(c);
    }
    return c;
}

struct config { char *fn, *dsn; int n; char **fields; };

static apr_status_t acquire(void **slot, void *data, apr_pool_t *memory) {
    (void)memory;
    struct config *cfg = data;
    PGconn *c = open_connection(cfg->fn, cfg->dsn, cfg->n, cfg->fields);
    if (!c || PQstatus(c) != CONNECTION_OK) {
        if (c) {
            fputs(PQerrorMessage(c),stderr);
            PQfinish(c);
        }
        return APR_EGENERAL;
    }
    *slot = c;
    return APR_SUCCESS;
}

static apr_status_t release(void *c, void *data, apr_pool_t *memory) {
    (void)data;
    (void)memory;
    PQfinish(c);
    return APR_SUCCESS;
}

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    struct config cfg = {argv[1], argv[2], argc-3, argv+3};
    void *held[2];
    apr_pool_t *memory;
    apr_reslist_t *pool = NULL;
    if (!strcmp(getenv("DIRECT"),"no")) {
        if (apr_initialize() || apr_pool_create(&memory, NULL) ||
            apr_reslist_create(&pool,0,2,2,0,acquire,release,&cfg,memory))
            return 3;
    }
    for (int i=0; i<2; ++i) {
        if (pool ? apr_reslist_acquire(pool,&held[i]) : acquire(&held[i],&cfg,NULL))
            return 1;
        printf("%d\n",PQbackendPID(held[i]));
        fflush(stdout);
        char line[16];
        if (!fgets(line,sizeof line,stdin)) return 2;
    }
    for (int i=0; i<2; ++i) {
        if (pool) apr_reslist_release(pool,held[i]);
        else PQfinish(held[i]);
    }
    if (pool) {
        apr_pool_destroy(memory);
        apr_terminate();
    }
}
