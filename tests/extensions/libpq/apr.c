#define _POSIX_C_SOURCE 200809L
#include <apr_reslist.h>
#include <libpq-fe.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int read_line(FILE *file, char **value) {
    size_t capacity = 0;
    if (getline(value, &capacity, file) < 0) return 0;
    (*value)[strcspn(*value, "\r\n")] = '\0';
    return 1;
}

static apr_status_t open_connection(void **out, void *context, apr_pool_t *memory) {
    const int cert = strcmp(context, "cert") == 0;
    FILE *file = fopen(cert ? "stage" : "login", "r");
    if (!file) return APR_EGENERAL;
    char *user = NULL, *password = NULL;
    int ok = read_line(file, &user) && (cert || read_line(file, &password));
    fclose(file);
    if (!ok) {
        free(user);
        free(password);
        return APR_EGENERAL;
    }
    char certificate[6], key[6];
    snprintf(certificate, sizeof certificate, "%.1s.crt", user);
    snprintf(key, sizeof key, "%.1s.key", user);
    const char *keys[] = {"host", "port", "dbname", "sslmode", "sslrootcert",
                         "user", "password", "sslcert", "sslkey", NULL};
    const char *values[] = {"127.0.0.1", getenv("PORT"), "postgres", "verify-full", "root.crt",
                           cert ? "reader" : user, password,
                           cert ? certificate : NULL, cert ? key : NULL, NULL};
    PGconn *connection = PQconnectdbParams(keys, values, 0);
    free(user);
    free(password);
    if (PQstatus(connection) != CONNECTION_OK) {
        fprintf(stderr, "%s", PQerrorMessage(connection));
        PQfinish(connection);
        return APR_EGENERAL;
    }
    *out = connection;
    return APR_SUCCESS;
}

static apr_status_t close_connection(void *connection, void *context, apr_pool_t *memory) {
    PQfinish(connection);
    return APR_SUCCESS;
}

static int report(void *connection) {
    printf("%d\n", PQbackendPID(connection));
    fflush(stdout);
    char line[16];
    return fgets(line, sizeof line, stdin) != NULL;
}

int main(int argc, char **argv) {
    if (argc != 2 || apr_initialize()) return 1;
    apr_pool_t *memory;
    if (apr_pool_create(&memory, NULL)) return 1;
    apr_reslist_t *pool;
    void *first, *second;
    if (apr_reslist_create(&pool, 0, 2, 2, 0, open_connection, close_connection,
                           argv[1], memory) || apr_reslist_acquire(pool, &first)) return 1;
    if (report(first)) {
        if (apr_reslist_acquire(pool, &second)) return 1;
        report(second);
        apr_reslist_release(pool, second);
    }
    apr_reslist_release(pool, first);
    apr_pool_destroy(memory);
    apr_terminate();
}
