package com.example.demo.agent.orchestration;

import com.example.demo.agent.memory.AgentMemoryService;
import com.example.demo.agent.memory.ConversationContext;
import com.example.demo.agent.tools.Tool;
import com.example.demo.agent.tools.ToolRegistry;
import com.example.demo.agent.tools.ToolResult;
import com.example.demo.incident.Incident;
import com.example.demo.incident.IncidentRepository;
import com.example.demo.knowledge.KnowledgeBase;
import com.example.demo.knowledge.KnowledgeBaseRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Slf4j
@Service
public class AgentOrchestrator {

    private final ChatClient.Builder chatClientBuilder;
    private final ToolRegistry toolRegistry;
    private final AgentMemoryService memoryService;
    private final IncidentRepository incidentRepository;
    private final KnowledgeBaseRepository knowledgeBaseRepository;

    public AgentOrchestrator(
            org.springframework.beans.factory.ObjectProvider<ChatClient.Builder> chatClientBuilderProvider,
            ToolRegistry toolRegistry,
            AgentMemoryService memoryService,
            IncidentRepository incidentRepository,
            KnowledgeBaseRepository knowledgeBaseRepository) {
        this.chatClientBuilder = chatClientBuilderProvider.getIfAvailable();
        this.toolRegistry = toolRegistry;
        this.memoryService = memoryService;
        this.incidentRepository = incidentRepository;
        this.knowledgeBaseRepository = knowledgeBaseRepository;
    }

    public AgentResponse investigateIncident(Long incidentId) {
        Incident incident = incidentRepository.findById(incidentId)
                .orElseThrow(() -> new IllegalArgumentException("Incident not found: " + incidentId));

        log.info("Starting investigation for incident: {}", incidentId);

        ConversationContext context = memoryService.getContext("session-" + incidentId);
        if (context == null) {
            context = memoryService.createContext(incidentId);
        }

        List<KnowledgeBase> relevantKnowledge = knowledgeBaseRepository
                .searchByQuery(incident.getTitle());

        String agentResponse;

        if (chatClientBuilder == null) {
            // Fallback to rule-based analysis when no AI is configured
            agentResponse = generateRuleBasedAnalysis(incident, relevantKnowledge);
            log.warn("Using rule-based analysis (no AI configured)");
        } else {
            String systemPrompt = buildSystemPrompt(relevantKnowledge);
            String userPrompt = buildUserPrompt(incident, context);

            ChatClient chatClient = chatClientBuilder.build();

            agentResponse = chatClient.prompt()
                    .system(systemPrompt)
                    .user(userPrompt)
                    .call()
                    .content();
        }

        memoryService.addMessage(context.getSessionId(),
                ConversationContext.Message.builder()
                        .role("assistant")
                        .content(agentResponse)
                        .timestamp(LocalDateTime.now())
                        .build());

        memoryService.addMessage(context.getSessionId(),
                ConversationContext.Message.builder()
                        .role("user")
                        .content(buildUserPrompt(incident, context))
                        .timestamp(LocalDateTime.now())
                        .build());

        AgentResponse response = AgentResponse.builder()
                .incidentId(incidentId)
                .analysis(agentResponse)
                .recommendedActions(extractRecommendedActions(agentResponse))
                .confidence(0.85)
                .build();

        incident.setAgentAnalysis(agentResponse);
        incident.setStatus(Incident.Status.ANALYZING);
        incidentRepository.save(incident);

        return response;
    }

    private String generateRuleBasedAnalysis(Incident incident, List<KnowledgeBase> knowledge) {
        StringBuilder analysis = new StringBuilder();
        analysis.append("RULE-BASED ANALYSIS (AI not configured):\n\n");
        analysis.append("Incident: ").append(incident.getTitle()).append("\n");
        analysis.append("Type: ").append(incident.getType()).append("\n");
        analysis.append("Severity: ").append(incident.getSeverity()).append("\n\n");

        analysis.append("DIAGNOSTIC RECOMMENDATIONS:\n");
        analysis.append("1. Run log_analyzer tool to check for error patterns\n");
        analysis.append("2. Run metrics_analyzer tool to check system health\n");

        if (incident.getType() == Incident.IncidentType.POD_CRASH_LOOP) {
            analysis.append("3. Check pod logs for crash reasons\n");
            analysis.append("4. Verify image and configuration\n");
        } else if (incident.getType() == Incident.IncidentType.HIGH_LATENCY) {
            analysis.append("3. Check database query performance\n");
            analysis.append("4. Review external API response times\n");
        } else if (incident.getType() == Incident.IncidentType.MEMORY_LEAK) {
            analysis.append("3. Analyze heap dump if available\n");
            analysis.append("4. Check for increasing memory usage patterns\n");
        }

        analysis.append("\nRECOMMENDED ACTIONS:\n");
        analysis.append("- Use available diagnostic tools to gather more information\n");
        analysis.append("- Based on findings, consider service_restart or scale_service\n");
        analysis.append("- For configuration issues, use config_update tool\n");

        return analysis.toString();
    }

    public ToolResult executeTool(String toolName, Map<String, Object> parameters) {
        Tool tool = toolRegistry.getTool(toolName);
        if (tool == null) {
            log.error("Tool not found: {}", toolName);
            return ToolResult.failure("Tool not found: " + toolName);
        }

        log.info("Executing tool: {} with parameters: {}", toolName, parameters);
        return tool.execute(parameters);
    }

    public Tool getTool(String toolName) {
        return toolRegistry.getTool(toolName);
    }

    private String buildSystemPrompt(List<KnowledgeBase> knowledge) {
        StringBuilder prompt = new StringBuilder();
        prompt.append("You are an expert SRE troubleshooting agent. Your role is to analyze incidents, ");
        prompt.append("identify root causes, and recommend remediation actions.\n\n");

        if (!knowledge.isEmpty()) {
            prompt.append("RELEVANT KNOWLEDGE BASE:\n");
            for (KnowledgeBase kb : knowledge) {
                prompt.append(String.format("- %s: %s\n", kb.getTitle(), kb.getResolutionSteps()));
            }
            prompt.append("\n");
        }

        prompt.append("AVAILABLE TOOLS:\n");
        for (Tool tool : toolRegistry.getAllTools()) {
            prompt.append(String.format("- %s: %s (requires approval: %s)\n",
                    tool.getName(), tool.getDescription(), tool.requiresApproval()));
        }

        prompt.append("\nWhen analyzing incidents:\n");
        prompt.append("1. First understand the problem from the description\n");
        prompt.append("2. Use diagnostic tools to gather more information\n");
        prompt.append("3. Analyze the data to identify the root cause\n");
        prompt.append("4. Recommend specific actions with clear reasoning\n");
        prompt.append("5. For any destructive action, explicitly state it requires approval\n");

        return prompt.toString();
    }

    private String buildUserPrompt(Incident incident, ConversationContext context) {
        StringBuilder prompt = new StringBuilder();
        prompt.append("INCIDENT DETAILS:\n");
        prompt.append(String.format("Title: %s\n", incident.getTitle()));
        prompt.append(String.format("Description: %s\n", incident.getDescription()));
        prompt.append(String.format("Severity: %s\n", incident.getSeverity()));
        prompt.append(String.format("Type: %s\n", incident.getType()));
        prompt.append(String.format("Affected Services: %s\n", incident.getAffectedServices()));

        if (!context.getMessages().isEmpty()) {
            prompt.append("\nPREVIOUS CONVERSATION:\n");
            for (ConversationContext.Message msg : context.getMessages()) {
                prompt.append(String.format("%s: %s\n", msg.getRole(), msg.getContent()));
            }
        }

        prompt.append("\nPlease analyze this incident and provide:\n");
        prompt.append("1. Your assessment of the problem\n");
        prompt.append("2. Likely root cause\n");
        prompt.append("3. Recommended diagnostic tools to use\n");
        prompt.append("4. Suggested remediation actions\n");

        return prompt.toString();
    }

    private List<String> extractRecommendedActions(String response) {
        List<String> actions = new java.util.ArrayList<>();
        if (response.contains("restart")) {
            actions.add("service_restart");
        }
        if (response.contains("scale")) {
            actions.add("scale_service");
        }
        if (response.contains("config")) {
            actions.add("config_update");
        }
        return actions;
    }
}
