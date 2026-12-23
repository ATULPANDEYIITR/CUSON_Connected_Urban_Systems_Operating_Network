#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <queue>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

struct Dependency { std::string id; double threshold; };
struct Service {
    std::string id, name, sector, unit;
    double capacity, demand, availability, priority_weight;
    std::vector<Dependency> dependencies;
};
struct Result {
    const Service* service;
    double availability, available_capacity, delivered, coverage;
    std::string status;
};

static std::string status_for(double value) {
    if (value >= 0.9) return "healthy";
    if (value >= 0.6) return "degraded";
    return "critical";
}

static std::vector<Service> default_services() {
    return {
        {"power_grid", "Electric power grid", "energy", "MW", 1000, 820, 0.98, 1.0, {}},
        {"water_utility", "Water utility", "water", "ML/day", 900, 720, 0.97, 1.0, {{"power_grid", 0.8}}},
        {"telecom_network", "Telecommunications network", "telecommunications", "Gbps", 1200, 950, 0.99, 1.0, {{"power_grid", 0.85}}},
        {"healthcare_network", "Healthcare facilities", "healthcare", "beds", 600, 520, 0.99, 1.0, {{"power_grid", 0.9}, {"water_utility", 0.85}, {"telecom_network", 0.8}}},
        {"public_transport", "Public transport network", "transport", "passenger-trips/day", 1400, 1100, 0.96, 1.0, {{"power_grid", 0.75}, {"telecom_network", 0.7}}},
        {"waste_services", "Waste management", "waste", "tonnes/day", 500, 420, 0.95, 1.0, {{"power_grid", 0.7}, {"water_utility", 0.7}}},
        {"emergency_response", "Emergency response network", "public_safety", "response-teams", 450, 380, 0.99, 1.0, {{"power_grid", 0.85}, {"telecom_network", 0.85}, {"public_transport", 0.75}}}
    };
}

static std::vector<Result> simulate(const std::vector<Service>& services) {
    std::unordered_map<std::string, std::size_t> indexes;
    for (std::size_t i = 0; i < services.size(); ++i) {
        const auto& item = services[i];
        if (!indexes.emplace(item.id, i).second) throw std::runtime_error("duplicate service ID");
        if (!std::isfinite(item.capacity) || item.capacity <= 0 || !std::isfinite(item.demand) || item.demand < 0 ||
            !std::isfinite(item.availability) || item.availability < 0 || item.availability > 1 ||
            !std::isfinite(item.priority_weight) || item.priority_weight < 0.01 || item.priority_weight > 100.0)
            throw std::runtime_error("invalid capacity, demand, availability, or priority weight");
    }
    std::vector<std::size_t> degree(services.size(), 0);
    std::vector<std::vector<std::size_t>> consumers(services.size());
    for (std::size_t i = 0; i < services.size(); ++i) {
        for (const auto& dependency : services[i].dependencies) {
            auto found = indexes.find(dependency.id);
            if (found == indexes.end()) throw std::runtime_error("unknown dependency: " + dependency.id);
            if (!std::isfinite(dependency.threshold) || dependency.threshold < 0.01 || dependency.threshold > 1)
                throw std::runtime_error("invalid dependency threshold");
            ++degree[i];
            consumers[found->second].push_back(i);
        }
    }
    std::queue<std::size_t> ready;
    for (std::size_t i = 0; i < degree.size(); ++i) if (degree[i] == 0) ready.push(i);
    std::vector<std::size_t> order;
    while (!ready.empty()) {
        auto current = ready.front(); ready.pop(); order.push_back(current);
        for (auto next : consumers[current]) if (--degree[next] == 0) ready.push(next);
    }
    if (order.size() != services.size()) throw std::runtime_error("dependency cycle detected");

    std::vector<double> effective(services.size(), 0.0);
    std::vector<bool> computed(services.size(), false);
    std::vector<Result> results;
    for (auto current : order) {
        const auto& item = services[current];
        double availability = item.availability;
        for (const auto& dependency : item.dependencies) {
            auto upstream = indexes.at(dependency.id);
            if (!computed[upstream]) throw std::runtime_error("invalid dependency evaluation order");
            availability *= std::min(1.0, effective[upstream] / dependency.threshold);
        }
        effective[current] = availability;
        computed[current] = true;
        double available = item.capacity * availability;
        double delivered = std::min(item.demand, available);
        double coverage = item.demand == 0 ? 1.0 : delivered / item.demand;
        results.push_back({&item, availability, available, delivered, coverage, status_for(coverage)});
    }
    return results;
}

static void print_report(const std::vector<Result>& results, bool json) {
    double weighted_coverage = 0.0, total_weight = 0.0, availability = 0.0;
    for (const auto& result : results) {
        weighted_coverage += result.coverage * result.service->priority_weight;
        total_weight += result.service->priority_weight;
        availability += result.availability;
    }
    double coverage = total_weight == 0 ? 1.0 : weighted_coverage / total_weight;
    double mean = results.empty() ? 0.0 : availability / results.size();
    if (json) {
        std::cout << std::fixed << std::setprecision(6)
                  << "{\n  \"scenario\": \"Connected city baseline\",\n  \"service_count\": " << results.size()
                  << ",\n  \"mean_availability\": " << mean << ",\n  \"demand_coverage\": " << coverage
                  << ",\n  \"coverage_method\": \"priority_weighted_service_average\","
                  << "\n  \"status\": \"" << status_for(coverage) << "\",\n  \"services\": [\n";
        for (std::size_t i = 0; i < results.size(); ++i) {
            const auto& r = results[i]; const auto& s = *r.service;
            std::cout << "    {\"service_id\": \"" << s.id << "\", \"name\": \"" << s.name
                      << "\", \"sector\": \"" << s.sector << "\", \"unit\": \"" << s.unit
                      << "\", \"effective_availability\": " << r.availability
                      << ", \"available_capacity\": " << r.available_capacity << ", \"demand\": " << s.demand
                      << ", \"delivered\": " << r.delivered << ", \"demand_coverage\": " << r.coverage
                      << ", \"priority_weight\": " << s.priority_weight << ", \"status\": \"" << r.status << "\"}"
                      << (i + 1 == results.size() ? "\n" : ",\n");
        }
        std::cout << "  ]\n}\n";
    } else {
        std::cout << "CUSON | Connected city baseline\nSystem status: " << status_for(coverage)
                  << "\nPriority-weighted service coverage: " << std::fixed << std::setprecision(1) << coverage * 100
                  << "%\nMean service availability: " << mean * 100 << "%\n\nService results:\n";
        for (const auto& result : results) {
            std::cout << "- " << result.service->name << " [" << result.service->sector << "]: "
                      << result.status << "; availability " << result.availability * 100
                      << "%; coverage " << result.coverage * 100 << "%; delivered "
                      << result.delivered << "/" << result.service->demand << " " << result.service->unit
                      << "; priority weight " << result.service->priority_weight << "\n";
        }
    }
}

int main(int argc, char* argv[]) {
    bool json = false;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--json") json = true;
        else if (arg == "--help" || arg == "-h") {
            std::cout << "Usage: cuson [--json] [--help] [--version]\nRun the built-in connected-city infrastructure simulation.\n";
            return 0;
        } else if (arg == "--version") {
            std::cout << "CUSON 1.0.0\n"; return 0;
        } else {
            std::cerr << "CUSON error: unknown argument '" << arg << "'\n"; return 2;
        }
    }
    try { print_report(simulate(default_services()), json); }
    catch (const std::exception& error) { std::cerr << "CUSON error: " << error.what() << "\n"; return 2; }
    return 0;
}
