#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sql.h>
#include <sqlext.h>

#define CHECK(call) do { if (!SQL_SUCCEEDED(call)) { \
    fprintf(stderr, "%s failed\n", #call); exit(1); \
} } while (0)

static SQLHDBC connect_dsn(SQLHENV env)
{
    SQLHDBC dbc;
    SQLHSTMT stmt;
    SQLINTEGER pid;
    CHECK(SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
    char value[1024], user[40], password[96];
    FILE *input = fopen("input", "r");
    if (!input || !fgets(value, sizeof value, input)) exit(1);
    fclose(input);
    SQLRETURN rc;
    if (getenv("ARGUMENTS")) {
        if (sscanf(value, "%39s %95s", user, password) != 2) exit(1);
        rc = SQLConnect(dbc, (SQLCHAR *)"rotation", SQL_NTS,
                        (SQLCHAR *)user, SQL_NTS, (SQLCHAR *)password, SQL_NTS);
    } else {
        rc = SQLDriverConnect(dbc, NULL, (SQLCHAR *)value, SQL_NTS,
                              NULL, 0, NULL, SQL_DRIVER_NOPROMPT);
    }
    if (!SQL_SUCCEEDED(rc)) {
        SQLCHAR state[6], message[1024];
        CHECK(SQLGetDiagRec(SQL_HANDLE_DBC, dbc, 1, state, NULL, message, sizeof message, NULL));
        if (strstr((char *)message, "certificate verify failed")) {
            puts("untrusted");
            fflush(stdout);
            SQLFreeHandle(SQL_HANDLE_DBC, dbc);
            return SQL_NULL_HDBC;
        }
        fprintf(stderr, "ODBC connection failed (%s)\n", state);
        exit(1);
    }
    CHECK(SQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
    CHECK(SQLExecDirect(stmt, (SQLCHAR *)"SELECT pg_backend_pid()", SQL_NTS));
    CHECK(SQLFetch(stmt));
    CHECK(SQLGetData(stmt, 1, SQL_C_SLONG, &pid, sizeof pid, NULL));
    CHECK(SQLFreeHandle(SQL_HANDLE_STMT, stmt));
    printf("%d\n", pid);
    return dbc;
}

static void release(SQLHDBC dbc)
{
    if (dbc) {
        CHECK(SQLDisconnect(dbc));
        CHECK(SQLFreeHandle(SQL_HANDLE_DBC, dbc));
    }
}

int main(void)
{
    SQLHENV env;
    CHECK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    CHECK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    while (getchar() != EOF) {
        release(connect_dsn(env));
        fflush(stdout);
    }
    CHECK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    return 0;
}
