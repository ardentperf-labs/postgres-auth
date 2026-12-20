#include <apr_reslist.h>
#include <libpq-fe.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static apr_status_t open_connection(void **out, void *url, apr_pool_t *pool) {
    PGconn *conn = PQconnectdb(url);
    if (PQstatus(conn) != CONNECTION_OK) {
        fprintf(stderr, "%s", PQerrorMessage(conn));
        PQfinish(conn);
        return APR_EGENERAL;
    }
    *out = conn;
    return APR_SUCCESS;
}
static apr_status_t close_connection(void *c, void *url, apr_pool_t *pool) {
    PQfinish(c);
    return APR_SUCCESS;
}
int main(void) {
    apr_pool_t *memory;
    apr_reslist_t *pool;
    void *held[2];
    apr_initialize();
    apr_pool_create(&memory, NULL);
    int direct = !strcmp(getenv("DIRECT"),"yes");
    if (!direct && apr_reslist_create(&pool, 0, 2, 2, 0, open_connection, close_connection,
                           getenv("DATABASE_URL"), memory)) return 1;
    for (int i=0; i<2; ++i) {
        if (direct) held[i] = PQconnectdb(getenv("DATABASE_URL"));
        else if (apr_reslist_acquire(pool, &held[i])) return 1;
        printf("%d\n", PQbackendPID(held[i]));
        fflush(stdout);
        char line[16];
        if (!fgets(line, sizeof(line), stdin)) return 1;
    }
    for (int i=0; i<2; ++i) {
        if (direct) PQfinish(held[i]);
        else apr_reslist_release(pool, held[i]);
    }
    apr_pool_destroy(memory);
    apr_terminate();
}
