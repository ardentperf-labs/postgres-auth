#include <pqxx/pqxx>
#include <iostream>

void report(const pqxx::connection &conn) {
    std::cout << conn.backendpid() << std::endl;
    std::string line;
    std::getline(std::cin, line);
}
int main() {
    const char *url = std::getenv("DATABASE_URL");
    pqxx::connection first(url);
    report(first);
    pqxx::connection second(url);
    report(second);
}
