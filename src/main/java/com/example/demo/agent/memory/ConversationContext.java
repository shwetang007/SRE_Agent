package com.example.demo.agent.memory;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ConversationContext {

    private Long incidentId;
    private String sessionId;
    @Builder.Default
    private List<Message> messages = new ArrayList<>();
    @Builder.Default
    private Map<String, Object> metadata = Map.of();
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    @Data
    @Builder
    @NoArgsConstructor
    @AllArgsConstructor
    public static class Message {
        private String role;
        private String content;
        private LocalDateTime timestamp;
        private Map<String, Object> toolCalls;
    }
}
