package com.example.demo.agent.memory;

import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Service
public class AgentMemoryService {

    private final Map<String, ConversationContext> memoryStore = new ConcurrentHashMap<>();

    public ConversationContext createContext(Long incidentId) {
        String sessionId = "session-" + incidentId + "-" + System.currentTimeMillis();
        ConversationContext context = ConversationContext.builder()
                .incidentId(incidentId)
                .sessionId(sessionId)
                .messages(new ArrayList<>())
                .createdAt(LocalDateTime.now())
                .updatedAt(LocalDateTime.now())
                .build();
        memoryStore.put(sessionId, context);
        log.info("Created conversation context for incident: {}, session: {}", incidentId, sessionId);
        return context;
    }

    public ConversationContext getContext(String sessionId) {
        return memoryStore.get(sessionId);
    }

    public void addMessage(String sessionId, ConversationContext.Message message) {
        ConversationContext context = memoryStore.get(sessionId);
        if (context != null) {
            context.getMessages().add(message);
            context.setUpdatedAt(LocalDateTime.now());
        }
    }

    public void updateMetadata(String sessionId, Map<String, Object> metadata) {
        ConversationContext context = memoryStore.get(sessionId);
        if (context != null) {
            context.setMetadata(metadata);
            context.setUpdatedAt(LocalDateTime.now());
        }
    }

    public List<ConversationContext.Message> getRecentMessages(String sessionId, int limit) {
        ConversationContext context = memoryStore.get(sessionId);
        if (context == null) {
            return List.of();
        }
        int size = context.getMessages().size();
        int fromIndex = Math.max(0, size - limit);
        return context.getMessages().subList(fromIndex, size);
    }

    public void clearContext(String sessionId) {
        memoryStore.remove(sessionId);
        log.info("Cleared conversation context for session: {}", sessionId);
    }
}
