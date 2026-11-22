package com.example.demo.config;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolRegistry;
import com.example.demo.agent.tools.impl.ConfigUpdateTool;
import com.example.demo.agent.tools.impl.LogAnalyzerTool;
import com.example.demo.agent.tools.impl.MetricsAnalyzerTool;
import com.example.demo.agent.tools.impl.ScaleServiceTool;
import com.example.demo.agent.tools.impl.ServiceRestartTool;
import lombok.RequiredArgsConstructor;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class ToolAutoConfiguration {

    private final ToolRegistry toolRegistry;
    private final LogAnalyzerTool logAnalyzerTool;
    private final MetricsAnalyzerTool metricsAnalyzerTool;
    private final ServiceRestartTool serviceRestartTool;
    private final ConfigUpdateTool configUpdateTool;
    private final ScaleServiceTool scaleServiceTool;

    @EventListener(ApplicationReadyEvent.class)
    public void registerTools() {
        registerTool(logAnalyzerTool);
        registerTool(metricsAnalyzerTool);
        registerTool(serviceRestartTool);
        registerTool(configUpdateTool);
        registerTool(scaleServiceTool);
    }

    private void registerTool(Tool tool) {
        toolRegistry.registerTool(tool);
    }
}
