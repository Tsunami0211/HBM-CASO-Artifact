#include <filesystem>
#include <iostream>
#include <fstream>
#include <algorithm>
#include <cmath>
#include <numeric>
#include "frontend/frontend.h"
#include "base/exception.h"
#include "dram_controller/controller.h"

namespace Ramulator {

namespace fs = std::filesystem;

class ReadWriteTrace : public IFrontEnd, public Implementation {
  RAMULATOR_REGISTER_IMPLEMENTATION(IFrontEnd, ReadWriteTrace, "ReadWriteTrace", "Read/Write DRAM address vector trace.")

private:
    struct Trace {
        uint32_t instr_delta;
        bool is_write;
        AddrVec_t addr_vec;
        uint64_t target_cycle = 0;
    };

    std::vector<Trace> m_trace;
    size_t m_curr_trace_idx = 0;
    uint64_t m_current_cycle = 0;
    uint64_t m_total_cpu_cycles = 0;
    uint64_t m_total_instructions = 0;

    size_t m_read_requests_sent = 0;
    size_t m_write_requests_sent = 0;
    size_t m_read_cycles_waiting = 0;
    size_t m_write_cycles_waiting = 0;
    
    size_t m_channel_requests = 0;
    
    size_t m_requests_this_cycle = 0;
    size_t m_max_requests_per_cycle = 0;

    Logger_t m_logger;
    uint m_clock_ratio = 2;

public:
    void init() override {
        std::string trace_path_str = param<std::string>("path").desc("Path to trace file").required();
        m_clock_ratio = param<uint>("clock_ratio").required();

        m_logger = Logging::create_logger("ReadWriteTrace");
        m_logger->info("Loading trace {}", trace_path_str);

        init_trace(trace_path_str);
        calculate_target_cycles();
        
        m_total_cpu_cycles = 0;
        for (const auto& t : m_trace) {
            m_total_cpu_cycles += t.instr_delta;
        }
        m_total_instructions = m_trace.size();

        m_logger->info("Loaded {} entries, clock_ratio={}", m_trace.size(), m_clock_ratio);
        m_logger->info("Total CPU cycles in trace: {}", m_total_cpu_cycles);
        m_logger->info("Total instructions: {}", m_total_instructions);
        m_logger->info("Expected trace IPC: {:.4f}", (double)m_total_instructions / m_total_cpu_cycles);

        print_trace_statistics();

        register_stat(m_read_requests_sent).name("frontend_read_requests_sent");
        register_stat(m_write_requests_sent).name("frontend_write_requests_sent");
        register_stat(m_read_cycles_waiting).name("frontend_read_cycles_waiting_for_queue");
        register_stat(m_write_cycles_waiting).name("frontend_write_cycles_waiting_for_queue");
        register_stat(m_max_requests_per_cycle).name("frontend_max_requests_per_cycle");
        register_stat(m_channel_requests).name("frontend_channel_requests");
    }

    void tick() override {
        m_current_cycle++;
        m_requests_this_cycle = 0;
        
        if (m_curr_trace_idx >= m_trace.size()) return;

        // 在一个cycle内处理所有应该到达的请求
        while (m_curr_trace_idx < m_trace.size()) {
            const Trace& current_request = m_trace[m_curr_trace_idx];
            
            // 检查这个请求是否应该在当前cycle发送
            if (m_current_cycle < current_request.target_cycle) {
                break;  // 没有更多请求需要在这个cycle发送
            }

            bool ok = false;
            if (current_request.is_write) {
                ok = m_memory_system->send({current_request.addr_vec[0], Request::Type::Write});
                if (ok) {
                    m_write_requests_sent++;
                    m_channel_requests++;
                    m_requests_this_cycle++;
                    advance_to_next_request();
                } else {
                    m_write_cycles_waiting++;
                    // 不advance，下个cycle重试这个请求
                    break;
                }
            } else {
                ok = m_memory_system->send({current_request.addr_vec[0], Request::Type::Read});
                if (ok) {
                    m_read_requests_sent++;
                    m_channel_requests++;
                    m_requests_this_cycle++;
                    advance_to_next_request();
                } else {
                    m_read_cycles_waiting++;
                    // 不advance，下个cycle重试这个请求
                    break;
                }
            }
        }
        
        // 更新最大吞吐量统计
        if (m_requests_this_cycle > m_max_requests_per_cycle) {
            m_max_requests_per_cycle = m_requests_this_cycle;
        }
    }

    void finalize() override {
        double actual_cpu_cycles = m_current_cycle * m_clock_ratio;
        double actual_ipc = m_total_instructions / actual_cpu_cycles;
        double actual_cpi = actual_cpu_cycles / m_total_instructions;
        double expected_ipc = (double)m_total_instructions / m_total_cpu_cycles;
        double slowdown = actual_cpu_cycles / m_total_cpu_cycles;
        
        m_logger->info("=== Trace Execution Summary ===");
        m_logger->info("Requests: R={} sent, {} cycles waiting; W={} sent, {} cycles waiting",
                       m_read_requests_sent, m_read_cycles_waiting,
                       m_write_requests_sent, m_write_cycles_waiting);
        
        m_logger->info("=== Performance Metrics ===");
        m_logger->info("Expected CPU cycles (from trace): {}", m_total_cpu_cycles);
        m_logger->info("Actual CPU cycles (simulated): {:.0f}", actual_cpu_cycles);
        m_logger->info("Memory cycles: {}", m_current_cycle);
        m_logger->info("Clock ratio: {}", m_clock_ratio);
        m_logger->info("Total instructions: {}", m_total_instructions);
        m_logger->info("Expected IPC (trace): {:.4f}", expected_ipc);
        m_logger->info("Actual IPC (simulated): {:.4f}", actual_ipc);
        m_logger->info("Actual CPI (simulated): {:.4f}", actual_cpi);
        m_logger->info("Slowdown factor: {:.2f}x", slowdown);
        
        double read_throughput = (double)m_read_requests_sent / m_current_cycle;
        double write_throughput = (double)m_write_requests_sent / m_current_cycle;
        double total_throughput = read_throughput + write_throughput;
        
        m_logger->info("Throughput: read={:.4f} req/cycle, write={:.4f} req/cycle, total={:.4f} req/cycle",
                       read_throughput, write_throughput, total_throughput);
        m_logger->info("Max requests in a single cycle: {}", m_max_requests_per_cycle);
        m_logger->info("Total channel requests: {}", m_channel_requests);
    }

    bool is_finished() override {
        return m_curr_trace_idx >= m_trace.size();
    }

private:
    void advance_to_next_request() {
        m_curr_trace_idx++;
    }

    void calculate_target_cycles() {
        uint64_t cumulative_cpu_cycle = 0;
        for (auto& trace : m_trace) {
            cumulative_cpu_cycle += trace.instr_delta;
            trace.target_cycle = cumulative_cpu_cycle / m_clock_ratio;
        }
        if (!m_trace.empty()) {
            m_logger->info("Target cycle range: first={}, last={} (memory cycles)", 
                           m_trace[0].target_cycle,
                           m_trace.back().target_cycle);
        }
    }

    void print_trace_statistics() {
        if (m_trace.empty()) return;
        
        std::vector<uint32_t> deltas;
        size_t n_reads = 0, n_writes = 0;
        
        for (const auto &t : m_trace) {
            deltas.push_back(t.instr_delta);
            if (t.is_write) n_writes++; else n_reads++;
        }
        
        std::sort(deltas.begin(), deltas.end());
        size_t n = deltas.size();
        double avg = std::accumulate(deltas.begin(), deltas.end(), 0.0) / n;
        uint32_t median = deltas[n / 2];
        
        m_logger->info("=== Trace Statistics ===");
        m_logger->info("Instruction delta: min={}, max={}, median={}, avg={:.3f}, p90={}, p99={}",
                       deltas[0], deltas[n-1], median, avg,
                       deltas[size_t(n*0.9)], deltas[size_t(n*0.99)]);
        
        double read_ratio = n ? (double)n_reads / n : 0.0;
        double write_ratio = n ? (double)n_writes / n : 0.0;
        m_logger->info("Read ratio: {:.2f} ({} reqs), Write ratio: {:.2f} ({} reqs)", 
                       read_ratio, n_reads, write_ratio, n_writes);
        
        double mpki = (n * 1000.0) / m_total_instructions;
        m_logger->info("MPKI (Misses Per Kilo Instructions): {:.2f}", mpki);
    }

    void init_trace(const std::string &path) {
        fs::path p(path);
        if (!fs::exists(p)) throw ConfigurationError("Trace {} missing", path);
        
        std::ifstream f(p);
        if (!f.is_open()) throw ConfigurationError("Cannot open trace file {}", path);
        
        std::string line;
        size_t line_num = 0;
        while (std::getline(f, line)) {
            line_num++;
            if (line.empty()) continue;
            
            std::vector<std::string> tok;
            tokenize(tok, line, " ");
            
            if (tok.size() < 3) {
                m_logger->warn("Skipping malformed line {}: {}", line_num, line);
                continue;
            }
            
            try {
                uint32_t d = std::stoul(tok[0]);
                bool w = (tok[1] == "W" || tok[1] == "w");
                Addr_t a = (tok[2].rfind("0x", 0) == 0) ? 
                           std::stoull(tok[2], nullptr, 16) : 
                           std::stoull(tok[2]);
                
                AddrVec_t vec;
                vec.push_back(a);
                m_trace.push_back({d, w, vec});
            } catch (const std::exception& e) {
                m_logger->warn("Error parsing line {}: {} - {}", line_num, line, e.what());
            }
        }
        
        m_logger->info("Successfully parsed {} trace entries", m_trace.size());
    }
};

} // namespace Ramulator
