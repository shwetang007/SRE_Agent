package com.example.demo.action;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface ActionExecutionRepository extends JpaRepository<ActionExecution, Long> {
    List<ActionExecution> findByIncidentId(Long incidentId);
    List<ActionExecution> findByStatus(ActionExecution.ActionStatus status);
}
