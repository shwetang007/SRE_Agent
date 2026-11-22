package com.example.demo.web.controller;

import com.example.demo.action.ActionExecution;
import com.example.demo.action.ActionExecutionRepository;
import com.example.demo.action.safety.ApprovalService;
import com.example.demo.web.dto.IncidentResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@Slf4j
@RestController
@RequestMapping("/api/approvals")
@RequiredArgsConstructor
@CrossOrigin(origins = "*")
public class ApprovalController {

    private final ApprovalService approvalService;
    private final ActionExecutionRepository actionExecutionRepository;

    @PostMapping("/actions/{actionId}/approve")
    public ResponseEntity<IncidentResponse.ActionResponse> approveAction(
            @PathVariable Long actionId,
            @RequestParam String approvedBy) {

        ActionExecution action = approvalService.approveAction(actionId, approvedBy);
        return ResponseEntity.ok(toActionResponse(action));
    }

    @PostMapping("/actions/{actionId}/reject")
    public ResponseEntity<IncidentResponse.ActionResponse> rejectAction(
            @PathVariable Long actionId,
            @RequestParam String rejectedBy,
            @RequestParam String reason) {

        ActionExecution action = approvalService.rejectAction(actionId, rejectedBy, reason);
        return ResponseEntity.ok(toActionResponse(action));
    }

    @PostMapping("/actions/{actionId}/request")
    public ResponseEntity<IncidentResponse.ActionResponse> requestApproval(
            @PathVariable Long actionId,
            @RequestParam String requestedBy) {

        ActionExecution action = approvalService.requestApproval(actionId, requestedBy);
        return ResponseEntity.ok(toActionResponse(action));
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
