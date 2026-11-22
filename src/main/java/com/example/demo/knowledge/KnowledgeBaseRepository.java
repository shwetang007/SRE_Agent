package com.example.demo.knowledge;

import com.example.demo.incident.Incident;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface KnowledgeBaseRepository extends JpaRepository<KnowledgeBase, Long> {

    List<KnowledgeBase> findByIncidentType(Incident.IncidentType incidentType);

    @Query("SELECT kb FROM KnowledgeBase kb WHERE " +
           "LOWER(kb.problemDescription) LIKE LOWER(CONCAT('%', :query, '%')) OR " +
           "LOWER(kb.symptoms) LIKE LOWER(CONCAT('%', :query, '%')) OR " +
           "LOWER(kb.tags) LIKE LOWER(CONCAT('%', :query, '%'))")
    List<KnowledgeBase> searchByQuery(@Param("query") String query);

    List<KnowledgeBase> findByVerifiedTrueOrderByUseCountDesc();
}
