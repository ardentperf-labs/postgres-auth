#include <pqxx/pqxx>
#include <iostream>
#include <memory>
#include <vector>
using Client = std::unique_ptr<pqxx::connection>;
class Pool {
    std::vector<Client> idle;
public:
    Client borrow() {
        if (idle.empty()) return std::make_unique<pqxx::connection>(std::getenv("DATABASE_URL"));
        auto c = std::move(idle.back());
        idle.pop_back();
        return c;
    }
    void release(Client c) { idle.push_back(std::move(c)); }
};
int main() {
    Pool pool;
    Client held[2];
    for(auto &c : held) {
        c = std::string(std::getenv("DIRECT")) == "yes"
            ? std::make_unique<pqxx::connection>(std::getenv("DATABASE_URL")) : pool.borrow();
        std::cout << c->backendpid() << std::endl;
        std::string line;
        std::getline(std::cin, line);
    }
    if(std::string(std::getenv("DIRECT")) != "yes") for(auto &c : held) pool.release(std::move(c));
}
