package com.example.demo.agent.tools;

import java.util.Map;

public interface Tool {

    String getName();

    String getDescription();

    ToolResult execute(Map<String, Object> parameters);

    boolean requiresApproval();

    default boolean isAvailable() {
        return true;
    }
}
