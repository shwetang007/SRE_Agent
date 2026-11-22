package com.example.demo.agent.tools.impl;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class ServiceRestartTool implements Tool {

    @Override
    public String getName() {
        return "service_restart";
    }

    @Override
    public String getDescription() {
        return "Restarts a specific service or pod to recover from transient failures";
    }

    @Override
    public ToolResult execute(Map<String, Object> parameters) {
        try {
            String service = (String) parameters.get("service");
            String namespace = (String) parameters.getOrDefault("namespace", "default");
            boolean force = (Boolean) parameters.getOrDefault("force", false);

            log.info("Restarting service: {} in namespace: {}, force: {}", service, namespace, force);

            String result = executeMockRestart(service, namespace);

            return ToolResult.success(result, Map.of(
                    "service", service,
                    "namespace", namespace,
                    "restartTime", "2024-01-15T10:30:00Z"
            ));
        } catch (Exception e) {
            log.error("Service restart failed", e);
            return ToolResult.failure("Failed to restart service: " + e.getMessage());
        }
    }

    @Override
    public boolean requiresApproval() {
        return true;
    }

    private String executeMockRestart(String service, String namespace) {
        return String.format("""
                Service Restart Executed:
                - Service: %s
                - Namespace: %s
                - Status: Success
                - Pods restarted: 3
                - Downtime: 15 seconds
                - New pods ready: Yes
                - Health checks: Passing
                """, service, namespace);
    }
}
