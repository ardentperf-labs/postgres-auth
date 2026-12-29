// Exercise both ODBC calls with the native probe's handle setup and PID check.
static char *credential;
static int use_string;
#include <sql.h>
#include <sqlext.h>
#define SQLConnect(h,dsn,len,u,ulen,p,plen) (use_string ? \
    SQLDriverConnect(h,NULL,(SQLCHAR *)credential,SQL_NTS,NULL,0,NULL,SQL_DRIVER_NOPROMPT) : \
    SQLConnect(h,dsn,len,u,ulen,(SQLCHAR *)credential,SQL_NTS))
#define main probe_main
#include "../native/odbc/probe.c"
#undef main

int main(int argc, char **argv) {
    FILE *f = fopen("password.txt","r");
    size_t capacity = 0;
    if (argc != 2 || !f || getline(&credential,&capacity,f) < 0) return 1;
    fclose(f);
    use_string = strcmp(argv[1],"string") == 0;
    return probe_main();
}
