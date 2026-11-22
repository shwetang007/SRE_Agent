package com.example.demo.incident;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface IncidentRepository extends JpaRepository<Incident, Long> {
    List<Incident> findByStatus(Incident.Status status);
    List<Incident> findBySeverity(Incident.Severity severity);
    List<Incident> findByType(Incident.IncidentType type);
}
