package com.example.demo.web.dto;

import com.example.demo.incident.Incident;
import jakarta.validation.constraints.NotBlank;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class IncidentRequest {

    @NotBlank
    private String title;

    private String description;

    private Incident.Severity severity;

    private Incident.IncidentType type;

    private String affectedServices;

    private String createdBy;
}
