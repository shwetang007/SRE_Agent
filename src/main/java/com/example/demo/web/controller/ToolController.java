package com.example.demo.web.controller;

import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolRegistry;
import com.example.demo.agent.tools.ToolResult;
import com.example.demo.agent.orchestration.AgentOrchestrator;
import com.example.demo.web.dto.ToolExecutionRequest;
import com.example.demo.web.dto.ToolExecutionResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Slf4j
@RestController
@RequestMapping("/api/tools")
@RequiredArgsConstructor
@CrossOrigin(origins = "*")
public class ToolController {

    private final ToolRegistry toolRegistry;
    private final AgentOrchestrator orchestrator;

    @GetMapping
    public ResponseEntity<List<ToolInfo>> getAllTools() {
        List<ToolInfo> tools = toolRegistry.getAllTools().stream()
                .map(tool -> new ToolInfo(
                        tool.getName(),
                        tool.getDescription(),
                        tool.requiresApproval(),
                        tool.isAvailable()
                ))
                .collect(Collectors.toList());
        return ResponseEntity.ok(tools);
    }

    @PostMapping("/execute")
    public ResponseEntity<ToolExecutionResponse> executeTool(@RequestBody ToolExecutionRequest request) {
        ToolResult result = orchestrator.executeTool(request.getToolName(), request.getParameters());

        ToolExecutionResponse response = ToolExecutionResponse.builder()
                .success(result.isSuccess())
                .output(result.getOutput())
                .error(result.getError())
                .data(result.getData())
                .build();

        return ResponseEntity.ok(response);
    }

    @GetMapping("/{name}")
    public ResponseEntity<ToolInfo> getTool(@PathVariable String name) {
        Tool tool = toolRegistry.getTool(name);
        if (tool == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok(new ToolInfo(
                tool.getName(),
                tool.getDescription(),
                tool.requiresApproval(),
                tool.isAvailable()
        ));
    }

    public record ToolInfo(
            String name,
            String description,
            boolean requiresApproval,
            boolean available
    ) {}
}
