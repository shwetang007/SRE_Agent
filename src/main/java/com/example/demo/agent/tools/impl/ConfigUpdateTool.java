package com.example.demo.agent.tools.impl;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class ConfigUpdateTool implements Tool {

    @Override
    public String getName() {
        return "config_update";
    }

    @Override
    public String getDescription() {
        return "Updates configuration (environment variables, configmaps, secrets) for a service";
    }

    @Override
    public ToolResult execute(Map<String, Object> parameters) {
        try {
            String service = (String) parameters.get("service");
            String configType = (String) parameters.get("configType");
            Map<String, String> updates = (Map<String, String>) parameters.get("updates");

            log.info("Updating config for service: {}, type: {}", service, configType);

            String result = executeMockConfigUpdate(service, configType, updates);

            return ToolResult.success(result, Map.of(
                    "service", service,
                    "configType", configType,
                    "updatedKeys", updates.size()
            ));
        } catch (Exception e) {
            log.error("Config update failed", e);
            return ToolResult.failure("Failed to update config: " + e.getMessage());
        }
    }

    @Override
    public boolean requiresApproval() {
        return true;
    }

    private String executeMockConfigUpdate(String service, String configType, Map<String, String> updates) {
        return String.format("""
                Configuration Update Executed:
                - Service: %s
                - Config Type: %s
                - Updated Keys: %d
                - Changes Applied: %s
                - Rollback Available: Yes
                - Service Reload Required: Yes
                - Status: Success
                """, service, configType, updates.size(), String.join(", ", updates.keySet()));
    }
}
