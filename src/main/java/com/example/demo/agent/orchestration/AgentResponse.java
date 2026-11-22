package com.example.demo.agent.orchestration;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AgentResponse {

    private Long incidentId;
    private String analysis;
    private List<String> recommendedActions;
    private double confidence;
    private String rootCause;
    private String nextSteps;
}
