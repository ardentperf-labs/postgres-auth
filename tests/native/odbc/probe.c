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
    SQLRETURN rc = SQLConnect(dbc, (SQLCHAR *)"rotation", SQL_NTS, NULL, 0, NULL, 0);
    if (!SQL_SUCCEEDED(rc)) {
        SQLCHAR state[6], message[1024];
        CHECK(SQLGetDiagRec(SQL_HANDLE_DBC, dbc, 1, state, NULL, message, sizeof message, NULL));
        if (strstr((char *)message, "certificate verify failed")) {
            puts("untrusted");
            fflush(stdout);
            SQLFreeHandle(SQL_HANDLE_DBC, dbc);
            return SQL_NULL_HDBC;
        }
        fprintf(stderr, "SQLConnect failed (%s)\n", state);
        exit(1);
    }
    CHECK(SQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
    CHECK(SQLExecDirect(stmt, (SQLCHAR *)"SELECT pg_backend_pid()", SQL_NTS));
    CHECK(SQLFetch(stmt));
    CHECK(SQLGetData(stmt, 1, SQL_C_SLONG, &pid, sizeof pid, NULL));
    CHECK(SQLFreeHandle(SQL_HANDLE_STMT, stmt));
    printf("%d\n", pid);
    fflush(stdout);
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
    SQLHDBC first = connect_dsn(env);
    int command = getchar();
    if (command == 'r') {
        release(first);
        first = connect_dsn(env);
        command = getchar();
    }
    if (command == 'c') {
        SQLHDBC second = connect_dsn(env);
        getchar();  /* Keep both sessions available for server-side checks. */
        release(second);
    }
    release(first);
    CHECK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    return 0;
}
