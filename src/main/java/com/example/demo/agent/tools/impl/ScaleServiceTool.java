package com.example.demo.agent.tools.impl;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolResult;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class ScaleServiceTool implements Tool {

    @Override
    public String getName() {
        return "scale_service";
    }

    @Override
    public String getDescription() {
        return "Scales a service up or down by adjusting replica count";
    }

    @Override
    public ToolResult execute(Map<String, Object> parameters) {
        try {
            String service = (String) parameters.get("service");
            Integer replicas = (Integer) parameters.get("replicas");
            String namespace = (String) parameters.getOrDefault("namespace", "default");

            log.info("Scaling service: {} to {} replicas in namespace: {}", service, replicas, namespace);

            String result = executeMockScale(service, replicas, namespace);

            return ToolResult.success(result, Map.of(
                    "service", service,
                    "namespace", namespace,
                    "previousReplicas", 2,
                    "newReplicas", replicas
            ));
        } catch (Exception e) {
            log.error("Service scaling failed", e);
            return ToolResult.failure("Failed to scale service: " + e.getMessage());
        }
    }

    @Override
    public boolean requiresApproval() {
        return true;
    }

    private String executeMockScale(String service, int replicas, String namespace) {
        return String.format("""
                Service Scaling Executed:
                - Service: %s
                - Namespace: %s
                - Previous Replicas: 2
                - New Replicas: %d
                - Status: Success
                - Scaling Time: 45 seconds
                - All Pods Ready: Yes
                - Load Balancer Updated: Yes
                """, service, namespace, replicas);
    }
}
