#include <tao/pq.hpp>
#include <cstdlib>
#include <fstream>
#include <iostream>

int main() {
    std::ifstream config(std::getenv("DATABASE_URL_FILE"));
    std::string url;
    if (!std::getline(config, url)) return 1;
    const bool direct = std::string(std::getenv("DIRECT")) == "yes";
    auto pool = direct ? nullptr : tao::pq::connection_pool::create(url);
    std::shared_ptr<tao::pq::connection> held[2];
    for (auto &c : held) {
        c = pool ? pool->connection() : tao::pq::connection::create(url);
        std::cout << c->execute("select pg_backend_pid()").as<int>() << std::endl;
        std::string next;
        std::getline(std::cin, next);
    }
}
