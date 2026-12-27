#include <tao/pq.hpp>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>

class scoped_env {
    const char* name;
    std::optional<std::string> previous;
public:
    scoped_env(const char* key, const std::string& value) : name(key) {
        if (const auto* current = std::getenv(name))
            previous = current;
        if (setenv(name, value.c_str(), 1) != 0)
            throw std::runtime_error("could not set libpq environment");
    }
    scoped_env(const scoped_env&) = delete;
    scoped_env& operator=(const scoped_env&) = delete;
    ~scoped_env() {
        if (previous) setenv(name, previous->c_str(), 1);
        else unsetenv(name);
    }
};

class credential_pool : public tao::pq::connection_pool {
public:
    using connection_pool::connection_pool;
    bool certificate = false;
protected:
    auto v_create() const -> std::unique_ptr<tao::pq::connection> override {
        // Only the base factory can construct the unique connection it returns.
        // This single-threaded probe supplies defaults for that one call.
        if (certificate) {
            std::ifstream input("stage");
            std::string stage;
            if (!std::getline(input, stage))
                throw std::runtime_error("could not read stage");
            scoped_env cert("PGSSLCERT", stage + ".crt");
            scoped_env key("PGSSLKEY", stage + ".key");
            return connection_pool::v_create();
        }
        std::ifstream input("login");
        std::string user, password;
        if (!std::getline(input, user) || !std::getline(input, password))
            throw std::runtime_error("could not read login");
        scoped_env username("PGUSER", user);
        scoped_env secret("PGPASSWORD", password);
        return connection_pool::v_create();
    }
};

static bool report(tao::pq::connection& connection) {
    std::cout << connection.execute("select pg_backend_pid()").as<int>() << std::endl;
    std::string next;
    return static_cast<bool>(std::getline(std::cin, next));
}

int main(int argc, char** argv) {
    if (argc != 2) return 1;
    const bool certificate = std::string(argv[1]) == "cert";
    std::string info = "host=127.0.0.1 dbname=postgres sslmode=verify-full sslrootcert=root.crt port=";
    info += std::getenv("PORT");
    if (certificate) info += " user=reader";
    auto pool = tao::pq::connection_pool::create<credential_pool>(info);
    pool->certificate = certificate;
    auto first = pool->connection();
    if (report(*first)) {
        auto second = pool->connection();
        report(*second);
    }
}
