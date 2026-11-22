package com.example.demo.web.controller;

import com.example.demo.action.ActionExecution;
import com.example.demo.action.executor.ActionExecutorService;
import com.example.demo.agent.orchestration.AgentOrchestrator;
import com.example.demo.agent.orchestration.AgentResponse;
import com.example.demo.incident.Incident;
import com.example.demo.incident.IncidentRepository;
import com.example.demo.web.dto.*;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.stream.Collectors;

@Slf4j
@RestController
@RequestMapping("/api/incidents")
@RequiredArgsConstructor
@CrossOrigin(origins = "*")
public class IncidentController {

    private final IncidentRepository incidentRepository;
    private final AgentOrchestrator orchestrator;
    private final ActionExecutorService actionExecutorService;

    @PostMapping
    public ResponseEntity<IncidentResponse> createIncident(@Valid @RequestBody IncidentRequest request) {
        Incident incident = Incident.builder()
                .title(request.getTitle())
                .description(request.getDescription())
                .severity(request.getSeverity() != null ? request.getSeverity() : Incident.Severity.MEDIUM)
                .type(request.getType())
                .affectedServices(request.getAffectedServices())
                .status(Incident.Status.OPEN)
                .createdBy(request.getCreatedBy() != null ? request.getCreatedBy() : "system")
                .build();

        incident = incidentRepository.save(incident);
        log.info("Created incident: {}", incident.getId());

        return ResponseEntity.ok(toResponse(incident));
    }

    @GetMapping
    public ResponseEntity<List<IncidentResponse>> getAllIncidents() {
        List<IncidentResponse> incidents = incidentRepository.findAll().stream()
                .map(this::toResponse)
                .collect(Collectors.toList());
        return ResponseEntity.ok(incidents);
    }

    @GetMapping("/{id}")
    public ResponseEntity<IncidentResponse> getIncident(@PathVariable Long id) {
        Incident incident = incidentRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Incident not found: " + id));
        return ResponseEntity.ok(toResponse(incident));
    }

    @PostMapping("/{id}/investigate")
    public ResponseEntity<AgentResponse> investigateIncident(@PathVariable Long id) {
        AgentResponse response = orchestrator.investigateIncident(id);
        return ResponseEntity.ok(response);
    }

    @PostMapping("/{id}/actions")
    public ResponseEntity<IncidentResponse.ActionResponse> createAction(
            @PathVariable Long id,
            @Valid @RequestBody ActionRequest request) {

        Incident incident = incidentRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Incident not found: " + id));

        ActionExecution action = actionExecutorService.createAction(
                incident,
                request.getActionType(),
                request.getDescription(),
                request.getParameters()
        );

        return ResponseEntity.ok(toActionResponse(action));
    }

    @PostMapping("/actions/{actionId}/execute")
    public ResponseEntity<IncidentResponse.ActionResponse> executeAction(@PathVariable Long actionId) {
        ActionExecution action = actionExecutorService.executeAction(actionId);
        return ResponseEntity.ok(toActionResponse(action));
    }

    @GetMapping("/{id}/actions")
    public ResponseEntity<List<IncidentResponse.ActionResponse>> getActions(@PathVariable Long id) {
        List<ActionExecution> actions = actionExecutorService.getActionRepository().findByIncidentId(id);
        List<IncidentResponse.ActionResponse> response = actions.stream()
                .map(this::toActionResponse)
                .collect(Collectors.toList());
        return ResponseEntity.ok(response);
    }

    @PatchMapping("/{id}")
    public ResponseEntity<IncidentResponse> updateIncident(
            @PathVariable Long id,
            @RequestBody IncidentRequest request) {

        Incident incident = incidentRepository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Incident not found: " + id));

        if (request.getTitle() != null) incident.setTitle(request.getTitle());
        if (request.getDescription() != null) incident.setDescription(request.getDescription());
        if (request.getSeverity() != null) incident.setSeverity(request.getSeverity());
        if (request.getType() != null) incident.setType(request.getType());
        if (request.getAffectedServices() != null) incident.setAffectedServices(request.getAffectedServices());

        incident = incidentRepository.save(incident);
        return ResponseEntity.ok(toResponse(incident));
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteIncident(@PathVariable Long id) {
        incidentRepository.deleteById(id);
        return ResponseEntity.noContent().build();
    }

    private IncidentResponse toResponse(Incident incident) {
        return IncidentResponse.builder()
                .id(incident.getId())
                .title(incident.getTitle())
                .description(incident.getDescription())
                .severity(incident.getSeverity())
                .status(incident.getStatus())
                .type(incident.getType())
                .affectedServices(incident.getAffectedServices())
                .rootCause(incident.getRootCause())
                .resolution(incident.getResolution())
                .agentAnalysis(incident.getAgentAnalysis())
                .createdBy(incident.getCreatedBy())
                .createdAt(incident.getCreatedAt())
                .updatedAt(incident.getUpdatedAt())
                .resolvedAt(incident.getResolvedAt())
                .requiresHumanApproval(incident.getRequiresHumanApproval())
                .approvedBy(incident.getApprovedBy())
                .actions(incident.getActions().stream()
                        .map(this::toActionResponse)
                        .collect(Collectors.toList()))
                .build();
    }

    private IncidentResponse.ActionResponse toActionResponse(ActionExecution action) {
        return IncidentResponse.ActionResponse.builder()
                .id(action.getId())
                .actionType(action.getActionType())
                .description(action.getDescription())
                .status(action.getStatus().name())
                .output(action.getOutput())
                .requiresApproval(action.getRequiresApproval())
                .approved(action.getApproved())
                .approvedBy(action.getApprovedBy())
                .build();
    }
}
