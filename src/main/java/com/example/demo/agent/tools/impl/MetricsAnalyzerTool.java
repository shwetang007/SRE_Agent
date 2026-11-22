package com.example.demo.agent.tools.impl;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class MetricsAnalyzerTool implements Tool {

    @Override
    public String getName() {
        return "metrics_analyzer";
    }

    @Override
    public String getDescription() {
        return "Analyzes system metrics (CPU, memory, disk, network) to identify performance issues";
    }

    @Override
    public ToolResult execute(Map<String, Object> parameters) {
        try {
            String service = (String) parameters.get("service");
            String metricType = (String) parameters.getOrDefault("metricType", "all");

            log.info("Analyzing metrics for service: {}, type: {}", service, metricType);

            String analysis = generateMockMetricsAnalysis(service, metricType);

            return ToolResult.success(analysis, Map.of(
                    "service", service,
                    "metricType", metricType,
                    "cpuUsage", 87.5,
                    "memoryUsage", 92.3,
                    "diskUsage", 45.2
            ));
        } catch (Exception e) {
            log.error("Metrics analysis failed", e);
            return ToolResult.failure("Failed to analyze metrics: " + e.getMessage());
        }
    }

    @Override
    public boolean requiresApproval() {
        return false;
    }

    private String generateMockMetricsAnalysis(String service, String metricType) {
        return String.format("""
                Metrics Analysis for %s:
                - CPU Usage: 87.5%% (HIGH - above threshold of 80%%)
                - Memory Usage: 92.3%% (CRITICAL - above threshold of 90%%)
                - Disk Usage: 45.2%% (NORMAL)
                - Network I/O: 250 MB/s (NORMAL)
                - Thread Count: 245 (WARNING - near limit)
                - GC Time: 450ms/minute (ELEVATED)
                - Recommendation: Scale up service or optimize memory usage
                """, service);
    }
}
