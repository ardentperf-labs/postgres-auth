#include <libpq-fe.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <poll.h>

int main(int argc, char **argv) {
    char *pwd = NULL;
    size_t n = 0;
    FILE *file = fopen("secret", "r");
    if (argc != 2 || !file || getline(&pwd, &n, file) <= 0) return 1;
    fclose(file);
    pwd[strcspn(pwd,"\n")] = 0;
    const char *keys[] = {"host","port","dbname","user","password","sslmode","sslrootcert",NULL};
    const char *values[] = {"127.0.0.1",getenv("PORT"),"postgres","app",pwd,"verify-full","root.crt",NULL};
    PGconn *conn;
    if (!strcmp(argv[1],"PQsetdbLogin")) {
        setenv("PGSSLMODE","verify-full",1);
        setenv("PGSSLROOTCERT","root.crt",1);
        conn = PQsetdbLogin(values[0], values[1], NULL, NULL, values[2], values[3], pwd);
    } else if (!strcmp(argv[1],"PQconnectStartParams")) {
        conn = PQconnectStartParams(keys,values,0);
        PostgresPollingStatusType status = PGRES_POLLING_WRITING;
        while (status != PGRES_POLLING_OK) {
            if (status == PGRES_POLLING_FAILED) return 1;
            struct pollfd fd = {PQsocket(conn), status == PGRES_POLLING_READING ? POLLIN : POLLOUT, 0};
            if (poll(&fd,1,30000) <= 0) return 1;
            status = PQconnectPoll(conn);
        }
    } else conn = PQconnectdbParams(keys,values,0);
    free(pwd);
    if (PQstatus(conn) != CONNECTION_OK) return 1;
    printf("%d\n",PQbackendPID(conn));
    fflush(stdout);
    getchar();
    PQfinish(conn);
}
