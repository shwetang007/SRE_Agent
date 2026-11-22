package com.example.demo.action.executor;

import com.example.demo.action.ActionExecution;
import com.example.demo.action.ActionExecutionRepository;
import com.example.demo.agent.orchestration.AgentOrchestrator;
import com.example.demo.agent.tools.Tool;
import com.example.demo.incident.Incident;
import com.example.demo.incident.IncidentRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.Map;

@Slf4j
@Service
@RequiredArgsConstructor
public class ActionExecutorService {

    private final AgentOrchestrator orchestrator;
    private final ActionExecutionRepository actionExecutionRepository;
    private final IncidentRepository incidentRepository;
    private final ObjectMapper objectMapper;

    public ActionExecution createAction(Incident incident, String actionType, String description, Map<String, Object> parameters) {
        Tool tool = orchestrator.getTool(actionType);
        boolean requiresApproval = tool != null && tool.requiresApproval();

        ActionExecution action = ActionExecution.builder()
                .incident(incident)
                .actionType(actionType)
                .description(description)
                .parameters(mapToJson(parameters))
                .status(ActionExecution.ActionStatus.PENDING)
                .requiresApproval(requiresApproval)
                .build();

        return actionExecutionRepository.save(action);
    }

    public ActionExecution executeAction(Long actionId) {
        ActionExecution action = actionExecutionRepository.findById(actionId)
                .orElseThrow(() -> new IllegalArgumentException("Action not found: " + actionId));

        if (action.getRequiresApproval() && !action.getApproved()) {
            throw new IllegalStateException("Action requires approval before execution");
        }

        action.setStatus(ActionExecution.ActionStatus.IN_PROGRESS);
        actionExecutionRepository.save(action);

        long startTime = System.currentTimeMillis();

        try {
            Map<String, Object> parameters = jsonToMap(action.getParameters());
            var result = orchestrator.executeTool(action.getActionType(), parameters);

            action.setOutput(result.getOutput());
            action.setStatus(ActionExecution.ActionStatus.COMPLETED);
            action.setExecutedAt(LocalDateTime.now());
            action.setExecutionDurationMs((int) (System.currentTimeMillis() - startTime));

            updateIncidentStatus(action.getIncident());

        } catch (Exception e) {
            log.error("Action execution failed", e);
            action.setStatus(ActionExecution.ActionStatus.FAILED);
            action.setErrorMessage(e.getMessage());
            action.setExecutedAt(LocalDateTime.now());
        }

        return actionExecutionRepository.save(action);
    }

    private void updateIncidentStatus(Incident incident) {
        boolean allCompleted = actionExecutionRepository.findByIncidentId(incident.getId()).stream()
                .allMatch(a -> a.getStatus() == ActionExecution.ActionStatus.COMPLETED);

        if (allCompleted) {
            incident.setStatus(Incident.Status.RESOLVED);
            incident.setResolvedAt(LocalDateTime.now());
            incidentRepository.save(incident);
        }
    }

    private String mapToJson(Map<String, Object> map) {
        try {
            return objectMapper.writeValueAsString(map);
        } catch (Exception e) {
            return "{}";
        }
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> jsonToMap(String json) {
        try {
            return objectMapper.readValue(json, Map.class);
        } catch (Exception e) {
            return Map.of();
        }
    }

    public ActionExecutionRepository getActionRepository() {
        return actionExecutionRepository;
    }
}
