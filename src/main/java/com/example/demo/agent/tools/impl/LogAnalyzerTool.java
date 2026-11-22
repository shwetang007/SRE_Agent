package com.example.demo.agent.tools.impl;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class LogAnalyzerTool implements Tool {

    @Override
    public String getName() {
        return "log_analyzer";
    }

    @Override
    public String getDescription() {
        return "Analyzes application logs to identify error patterns, exceptions, and anomalies";
    }

    @Override
    public ToolResult execute(Map<String, Object> parameters) {
        try {
            String service = (String) parameters.get("service");
            String timeRange = (String) parameters.getOrDefault("timeRange", "1h");
            String logLevel = (String) parameters.getOrDefault("logLevel", "ERROR");

            log.info("Analyzing logs for service: {}, timeRange: {}, level: {}", service, timeRange, logLevel);

            String analysis = generateMockAnalysis(service, logLevel);

            return ToolResult.success(analysis, Map.of(
                    "service", service,
                    "timeRange", timeRange,
                    "errorCount", 15,
                    "warningCount", 42
            ));
        } catch (Exception e) {
            log.error("Log analysis failed", e);
            return ToolResult.failure("Failed to analyze logs: " + e.getMessage());
        }
    }

    @Override
    public boolean requiresApproval() {
        return false;
    }

    private String generateMockAnalysis(String service, String logLevel) {
        return String.format("""
                Log Analysis for %s:
                - Found 15 %s logs in the specified time range
                - Primary error pattern: ConnectionTimeoutException
                - Frequency: Errors occurring every 2-3 minutes
                - Affected components: Database connection pool
                - Recommendation: Check database connectivity and increase connection pool size
                """, service, logLevel);
    }
}
