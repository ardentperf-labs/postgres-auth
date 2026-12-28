#include <pqxx/pqxx>
#include <cstdlib>
#include <fstream>
#include <iostream>

void report(const pqxx::connection &conn) {
    std::cout << conn.backendpid() << std::endl;
    std::string line;
    std::getline(std::cin, line);
}
int main() {
    std::ifstream config(std::getenv("DATABASE_URL_FILE"));
    std::string url;
    if (!std::getline(config, url)) return 1;
    pqxx::connection first(url);
    report(first);
    pqxx::connection second(url);
    report(second);
}
