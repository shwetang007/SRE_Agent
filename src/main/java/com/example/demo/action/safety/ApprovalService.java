package com.example.demo.action.safety;

import com.example.demo.action.ActionExecution;
import com.example.demo.action.ActionExecutionRepository;
import com.example.demo.incident.Incident;
import com.example.demo.incident.IncidentRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;

@Slf4j
@Service
@RequiredArgsConstructor
public class ApprovalService {

    private final ActionExecutionRepository actionExecutionRepository;
    private final IncidentRepository incidentRepository;

    public ActionExecution requestApproval(Long actionId, String requestedBy) {
        ActionExecution action = actionExecutionRepository.findById(actionId)
                .orElseThrow(() -> new IllegalArgumentException("Action not found: " + actionId));

        action.setRequiresApproval(true);
        action.setStatus(ActionExecution.ActionStatus.PENDING);
        actionExecutionRepository.save(action);

        Incident incident = action.getIncident();
        incident.setRequiresHumanApproval(true);
        incident.setStatus(Incident.Status.AWAITING_APPROVAL);
        incidentRepository.save(incident);

        log.info("Approval requested for action: {} by: {}", actionId, requestedBy);
        return action;
    }

    public ActionExecution approveAction(Long actionId, String approvedBy) {
        ActionExecution action = actionExecutionRepository.findById(actionId)
                .orElseThrow(() -> new IllegalArgumentException("Action not found: " + actionId));

        action.setApproved(true);
        action.setApprovedBy(approvedBy);
        action.setApprovedAt(LocalDateTime.now());
        action.setStatus(ActionExecution.ActionStatus.APPROVED);
        actionExecutionRepository.save(action);

        Incident incident = action.getIncident();
        if (isAllActionsApproved(incident.getId())) {
            incident.setRequiresHumanApproval(false);
            incident.setStatus(Incident.Status.RESOLVING);
            incident.setApprovedBy(approvedBy);
            incidentRepository.save(incident);
        }

        log.info("Action approved: {} by: {}", actionId, approvedBy);
        return action;
    }

    public ActionExecution rejectAction(Long actionId, String rejectedBy, String reason) {
        ActionExecution action = actionExecutionRepository.findById(actionId)
                .orElseThrow(() -> new IllegalArgumentException("Action not found: " + actionId));

        action.setApproved(false);
        action.setErrorMessage(reason);
        action.setStatus(ActionExecution.ActionStatus.REJECTED);
        actionExecutionRepository.save(action);

        Incident incident = action.getIncident();
        incident.setStatus(Incident.Status.INVESTIGATING);
        incidentRepository.save(incident);

        log.info("Action rejected: {} by: {}, reason: {}", actionId, rejectedBy, reason);
        return action;
    }

    private boolean isAllActionsApproved(Long incidentId) {
        return actionExecutionRepository.findByIncidentId(incidentId).stream()
                .allMatch(a -> !a.getRequiresApproval() || a.getApproved());
    }
}
