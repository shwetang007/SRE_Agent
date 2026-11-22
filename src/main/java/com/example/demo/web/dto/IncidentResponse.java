package com.example.demo.web.dto;

import com.example.demo.incident.Incident;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class IncidentResponse {

    private Long id;
    private String title;
    private String description;
    private Incident.Severity severity;
    private Incident.Status status;
    private Incident.IncidentType type;
    private String affectedServices;
    private String rootCause;
    private String resolution;
    private String agentAnalysis;
    private String createdBy;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
    private LocalDateTime resolvedAt;
    private Boolean requiresHumanApproval;
    private String approvedBy;
    private List<ActionResponse> actions;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class ActionResponse {
        private Long id;
        private String actionType;
        private String description;
        private String status;
        private String output;
        private Boolean requiresApproval;
        private Boolean approved;
        private String approvedBy;
    }
}
