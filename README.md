# 🤖 Agentic Troubleshooting System

[![Java](https://img.shields.io/badge/Java-21-orange.svg)](https://openjdk.org/projects/jdk/21/)
[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.3.0-green.svg)](https://spring.io/projects/spring-boot)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![AI](https://img.shields.io/badge/AI-OpenAI%20GPT--4o-purple.svg)](https://openai.com/)

> An AI-powered incident investigation and automated resolution system that eliminates the need for senior SREs in daily troubleshooting scenarios.

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Usage Guide](#-usage-guide)
- [API Documentation](#-api-documentation)
- [Component Deep Dive](#-component-deep-dive)
- [Development Guide](#-development-guide)
- [Deployment](#-deployment)
- [Contributing](#-contributing)
- [License](#-license)
- [Contact](#-contact)

---

## 🎯 Overview

The Agentic Troubleshooting System is a production-grade Java/Spring Boot application that leverages AI to automatically investigate, diagnose, and resolve infrastructure incidents. It's designed to handle the day-to-day troubleshooting tasks that typically require senior Site Reliability Engineers (SREs).

### Problem Statement

Organizations face significant challenges with:
- **High SRE costs**: Senior engineers spend hours on routine troubleshooting
- **Slow incident resolution**: Manual investigation delays MTTR (Mean Time To Resolution)
- **Knowledge silos**: Tribal knowledge leaves with team members
- **Inconsistent responses**: Different engineers handle similar incidents differently

### Solution

This system provides:
- **AI-powered investigation**: Uses GPT-4o to analyze incidents intelligently
- **Automated diagnostics**: Executes diagnostic tools without human intervention
- **Safe remediation**: Human-in-the-loop approval for destructive actions
- **Knowledge base**: Learns from past incidents to improve over time
- **24/7 availability**: Reduces dependency on on-call engineers

---

## ✨ Features

### Core Capabilities

| Feature | Description |
|---------|-------------|
| 🤖 **AI Investigation** | GPT-4o powered incident analysis with context-aware reasoning |
| 🔧 **Diagnostic Tools** | Automated log analysis, metrics inspection, and health checks |
| 🛡️ **Safety Controls** | Approval workflow for destructive actions with audit trails |
| 📚 **Knowledge Base** | Stores and retrieves past incident resolutions |
| 🎯 **Incident Management** | Full lifecycle tracking from creation to resolution |
| 🔄 **Action Execution** | Automated service restarts, scaling, and configuration updates |
| 📊 **Real-time Monitoring** | Web-based dashboard for incident tracking and tool execution |

### Supported Incident Types

- 🔴 **Pod CrashLoopBackOff** - Kubernetes pod restart failures
- ⚡ **High Latency** - Performance degradation issues
- 💾 **Database Connection Issues** - Connection pool exhaustion
- 🧠 **Memory Leaks** - JVM memory consumption problems
- 💿 **Disk Space Issues** - Storage capacity problems
- 🔐 **Certificate Expiration** - SSL/TLS certificate validity
- 🌐 **API Failures** - External service integration issues

---

## 🏗️ Architecture

### System Architecture Diagram

```mermaid
graph TB
    subgraph "User Interface"
        WEB[Web Dashboard]
    end

    subgraph "API Layer"
        API[REST API Controllers]
    end

    subgraph "Agent Layer"
        ORCH[Agent Orchestrator]
        MEMORY[Agent Memory Service]
        TOOLS[Tool Registry]
    end

    subgraph "Tool Implementations"
        LOG[Log Analyzer]
        METRICS[Metrics Analyzer]
        RESTART[Service Restart]
        SCALE[Scale Service]
        CONFIG[Config Update]
    end

    subgraph "Safety Layer"
        APPROVAL[Approval Service]
        EXECUTOR[Action Executor]
    end

    subgraph "Data Layer"
        INCIDENT[(Incident DB)]
        KNOWLEDGE[(Knowledge Base)]
        ACTIONS[(Action Executions)]
    end

    subgraph "External Services"
        AI[OpenAI GPT-4o]
        K8S[Kubernetes API]
        MONITOR[Monitoring Systems]
    end

    WEB --> API
    API --> ORCH
    ORCH --> MEMORY
    ORCH --> TOOLS
    ORCH --> AI
    TOOLS --> LOG
    TOOLS --> METRICS
    TOOLS --> RESTART
    TOOLS --> SCALE
    TOOLS --> CONFIG
    RESTART --> K8S
    SCALE --> K8S
    CONFIG --> K8S
    LOG --> MONITOR
    METRICS --> MONITOR
    ORCH --> APPROVAL
    APPROVAL --> EXECUTOR
    EXECUTOR --> K8S
    API --> INCIDENT
    API --> KNOWLEDGE
    API --> ACTIONS
    ORCH --> KNOWLEDGE
    EXECUTOR --> ACTIONS
```

### Incident Resolution Flow

```mermaid
sequenceDiagram
    participant User as User
    participant Web as Web UI
    participant API as REST API
    participant Agent as Agent Orchestrator
    participant AI as OpenAI GPT-4o
    participant Tools as Tool Registry
    participant Safety as Approval Service
    participant DB as Database

    User->>Web: Create Incident
    Web->>API: POST /api/incidents
    API->>DB: Save Incident
    API-->>Web: Incident Created
    Web->>API: POST /api/incidents/{id}/investigate
    API->>Agent: investigateIncident()
    Agent->>DB: Retrieve Knowledge Base
    Agent->>AI: Send incident + context
    AI-->>Agent: Analysis + Recommendations
    Agent->>DB: Save Agent Analysis
    Agent-->>API: Investigation Results
    API-->>Web: Display Analysis

    User->>Web: Execute Tool
    Web->>API: POST /api/tools/execute
    API->>Tools: executeTool()
    Tools-->>API: Tool Results
    API-->>Web: Display Results

    User->>Web: Create Action
    Web->>API: POST /api/incidents/{id}/actions
    API->>Safety: Check if approval needed
    alt Requires Approval
        Safety-->>API: Approval Required
        API-->>Web: Show Approve Button
        User->>Web: Approve Action
        Web->>API: POST /api/approvals/actions/{id}/approve
        API->>Safety: approveAction()
    end
    API->>Tools: Execute Action
    Tools-->>API: Action Results
    API->>DB: Update Incident Status
    API-->>Web: Resolution Complete
```

---

## 📁 Project Structure

```
agentic-troubleshooting-system/
├── README.md                          # This file
├── pom.xml                            # Maven configuration
├── mvnw / mvnw.cmd                    # Maven wrapper scripts
├── .gitignore                         # Git ignore rules
├── src/
│   ├── main/
│   │   ├── java/com/example/demo/
│   │   │   ├── DemoApplication.java   # Main Spring Boot application
│   │   │   │
│   │   │   ├── agent/                 # AI Agent Core
│   │   │   │   ├── orchestration/     # Agent coordination logic
│   │   │   │   │   └── AgentOrchestrator.java
│   │   │   │   ├── tools/             # Tool system interface
│   │   │   │   │   ├── Tool.java
│   │   │   │   │   ├── ToolResult.java
│   │   │   │   │   └── ToolRegistry.java
│   │   │   │   ├── tools/impl/        # Tool implementations
│   │   │   │   │   ├── LogAnalyzerTool.java
│   │   │   │   │   ├── MetricsAnalyzerTool.java
│   │   │   │   │   ├── ServiceRestartTool.java
│   │   │   │   │   ├── ConfigUpdateTool.java
│   │   │   │   │   └── ScaleServiceTool.java
│   │   │   │   └── memory/            # Conversation memory
│   │   │   │       ├── ConversationContext.java
│   │   │   │       └── AgentMemoryService.java
│   │   │   │
│   │   │   ├── incident/              # Incident Management
│   │   │   │   ├── Incident.java       # Incident entity
│   │   │   │   └── IncidentRepository.java
│   │   │   │
│   │   │   ├── action/                # Action Execution
│   │   │   │   ├── ActionExecution.java
│   │   │   │   ├── ActionExecutionRepository.java
│   │   │   │   ├── executor/          # Action execution logic
│   │   │   │   │   └── ActionExecutorService.java
│   │   │   │   └── safety/            # Approval workflow
│   │   │   │       └── ApprovalService.java
│   │   │   │
│   │   │   ├── knowledge/             # Knowledge Base
│   │   │   │   ├── KnowledgeBase.java
│   │   │   │   └── KnowledgeBaseRepository.java
│   │   │   │
│   │   │   ├── web/                   # REST API & Web UI
│   │   │   │   ├── controller/         # REST controllers
│   │   │   │   │   ├── IncidentController.java
│   │   │   │   │   ├── ToolController.java
│   │   │   │   │   └── ApprovalController.java
│   │   │   │   └── dto/               # Data transfer objects
│   │   │   │       ├── IncidentRequest.java
│   │   │   │       ├── IncidentResponse.java
│   │   │   │       ├── ActionRequest.java
│   │   │   │       ├── ToolExecutionRequest.java
│   │   │   │       └── ToolExecutionResponse.java
│   │   │   │
│   │   │   └── config/                # Configuration
│   │   │       └── SecurityConfig.java
│   │   │
│   │   └── resources/
│   │       ├── application.properties  # Application configuration
│   │       ├── static/
│   │       │   └── index.html         # Web UI (single-page app)
│   │       └── templates/             # Server-side templates (if needed)
│   │
│   └── test/
│       └── java/com/example/demo/
│           └── DemoApplicationTests.java
│
└── target/                            # Compiled artifacts (generated)
```

---

## 🚀 Getting Started

### Prerequisites

- **Java 21** or higher ([Download](https://openjdk.org/projects/jdk/21/))
- **Maven 3.6+** ([Download](https://maven.apache.org/download.cgi))
- **OpenAI API Key** ([Get one here](https://platform.openai.com/api-keys))

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/shwetang007/agentic-troubleshooting-system.git
   cd agentic-troubleshooting-system
   ```

2. **Configure the application**
   
   Edit `src/main/resources/application.properties`:
   ```properties
   # Server Configuration
   server.port=8081

   # OpenAI Configuration
   spring.ai.openai.api-key=your-openai-api-key-here
   spring.ai.openai.chat.options.model=gpt-4o
   spring.ai.openai.chat.options.temperature=0.7
   ```

3. **Build the project**
   ```bash
   # Windows
   .\mvnw.cmd clean install

   # Linux/Mac
   ./mvnw clean install
   ```

4. **Run the application**
   ```bash
   # Windows
   .\mvnw.cmd spring-boot:run

   # Linux/Mac
   ./mvnw spring-boot:run
   ```

5. **Access the application**
   
   Open your browser and navigate to: **http://localhost:8081**

### Docker Installation (Optional)

```bash
# Build the Docker image
docker build -t agentic-troubleshooting-system .

# Run the container
docker run -p 8081:8081 \
  -e SPRING_AI_OPENAI_API_KEY=your-api-key \
  agentic-troubleshooting-system
```

---

## 📖 Usage Guide

### Quick Start

1. **Create an Incident**
   - Fill in the incident form with:
     - **Title**: e.g., "High latency in payment service"
     - **Description**: Detailed issue description
     - **Severity**: Low, Medium, High, or Critical
     - **Type**: Select from predefined incident types
     - **Affected Services**: Comma-separated service names
   - Click "Create Incident"
   - ✅ The AI will automatically investigate

2. **Review AI Analysis**
   - The AI provides:
     - Problem assessment
     - Likely root cause
     - Recommended diagnostic tools
     - Suggested remediation actions

3. **Run Diagnostic Tools**
   - Click on tool cards to execute:
     - `log_analyzer` - Analyze application logs
     - `metrics_analyzer` - Check system metrics
   - Review tool outputs

4. **Execute Remediation Actions**
   - Based on recommendations, create actions
   - For destructive actions (restart, scale, config update):
     - Click "Approve" to authorize
     - Click "Execute" to run the action
   - Monitor action execution status

### Detailed Workflow

```mermaid
graph LR
    A[Report Incident] --> B[AI Investigation]
    B --> C[Review Analysis]
    C --> D{Need More Info?}
    D -->|Yes| E[Run Diagnostic Tools]
    D -->|No| F[Create Remediation Action]
    E --> C
    F --> G{Requires Approval?}
    G -->|Yes| H[Human Approval]
    G -->|No| I[Execute Action]
    H --> I
    I --> J[Verify Resolution]
    J --> K{Resolved?}
    K -->|No| C
    K -->|Yes| L[Close Incident]
```

---

## 🔌 API Documentation

### Base URL
```
http://localhost:8081/api
```

### Endpoints

#### Incidents

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/incidents` | Create a new incident |
| GET | `/incidents` | List all incidents |
| GET | `/incidents/{id}` | Get incident details |
| PATCH | `/incidents/{id}` | Update incident |
| DELETE | `/incidents/{id}` | Delete incident |
| POST | `/incidents/{id}/investigate` | Run AI investigation |
| POST | `/incidents/{id}/actions` | Create an action |
| GET | `/incidents/{id}/actions` | List incident actions |

#### Tools

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/tools` | List available tools |
| GET | `/tools/{name}` | Get tool details |
| POST | `/tools/execute` | Execute a tool |

#### Approvals

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/approvals/actions/{id}/approve` | Approve an action |
| POST | `/approvals/actions/{id}/reject` | Reject an action |
| POST | `/approvals/actions/{id}/request` | Request approval |

### Example API Calls

#### Create Incident
```bash
curl -X POST http://localhost:8081/api/incidents \
  -H "Content-Type: application/json" \
  -d '{
    "title": "High latency in payment service",
    "description": "Payment API responses taking >5 seconds",
    "severity": "HIGH",
    "type": "HIGH_LATENCY",
    "affectedServices": "payment-service, order-service",
    "createdBy": "user"
  }'
```

#### Investigate Incident
```bash
curl -X POST http://localhost:8081/api/incidents/1/investigate
```

#### Execute Tool
```bash
curl -X POST http://localhost:8081/api/tools/execute \
  -H "Content-Type: application/json" \
  -d '{
    "toolName": "log_analyzer",
    "parameters": {
      "service": "payment-service",
      "timeRange": "1h",
      "logLevel": "ERROR"
    }
  }'
```

---

## 🔬 Component Deep Dive

### Agent Layer

#### AgentOrchestrator
The brain of the system that coordinates incident investigation.

**Responsibilities:**
- Manages conversation context with AI
- Coordinates tool execution
- Integrates knowledge base lookups
- Handles AI fallback to rule-based analysis

**Key Methods:**
```java
AgentResponse investigateIncident(Long incidentId)
ToolResult executeTool(String toolName, Map<String, Object> parameters)
```

#### Tool System
Extensible plugin architecture for adding diagnostic and remediation capabilities.

**Tool Interface:**
```java
public interface Tool {
    String getName();
    String getDescription();
    ToolResult execute(Map<String, Object> parameters);
    boolean requiresApproval();
}
```

**Available Tools:**
1. **LogAnalyzerTool** - Analyzes logs for error patterns
2. **MetricsAnalyzerTool** - Checks CPU, memory, disk, network metrics
3. **ServiceRestartTool** - Restarts Kubernetes pods/services
4. **ConfigUpdateTool** - Updates configuration maps and environment variables
5. **ScaleServiceTool** - Adjusts replica counts for services

### Safety Layer

#### ApprovalService
Ensures human oversight for destructive actions.

**Approval Workflow:**
1. Action created with `requiresApproval = true`
2. Incident status changes to `AWAITING_APPROVAL`
3. Human reviews and approves/rejects
4. If approved, action can be executed
5. Complete audit trail maintained

### Data Layer

#### Incident Entity
```java
@Entity
public class Incident {
    private Long id;
    private String title;
    private String description;
    private Severity severity;        // LOW, MEDIUM, HIGH, CRITICAL
    private Status status;            // OPEN, INVESTIGATING, ANALYZING, RESOLVED
    private IncidentType type;        // POD_CRASH_LOOP, HIGH_LATENCY, etc.
    private String agentAnalysis;     // AI-generated analysis
    private List<ActionExecution> actions;
}
```

#### Knowledge Base
Stores past incident resolutions for pattern matching and learning.

---

## 🛠️ Development Guide

### Adding a New Tool

1. **Create the tool class**
   ```java
   @Component
   public class MyCustomTool implements Tool {
       @Override
       public String getName() {
           return "my_custom_tool";
       }

       @Override
       public String getDescription() {
           return "Description of what this tool does";
       }

       @Override
       public ToolResult execute(Map<String, Object> parameters) {
           // Implementation
           return ToolResult.success("Tool executed successfully");
       }

       @Override
       public boolean requiresApproval() {
           return false; // or true for destructive actions
       }
   }
   ```

2. **Register the tool** (auto-registered via `@Component`)

3. **Test the tool**
   ```bash
   curl -X POST http://localhost:8081/api/tools/execute \
     -H "Content-Type: application/json" \
     -d '{"toolName": "my_custom_tool", "parameters": {}}'
   ```

### Adding a New Incident Type

1. **Update the IncidentType enum**
   ```java
   public enum IncidentType {
       // Existing types...
       MY_NEW_TYPE
   }
   ```

2. **Add rule-based analysis** (in `AgentOrchestrator.java`)
   ```java
   if (incident.getType() == IncidentType.MY_NEW_TYPE) {
       analysis.append("3. Specific diagnostic steps for this type\n");
   }
   ```

### Running Tests

```bash
# Run all tests
.\mvnw.cmd test

# Run specific test
.\mvnw.cmd test -Dtest=DemoApplicationTests
```

---

## 🌐 Deployment

### Production Checklist

- [ ] Replace H2 with PostgreSQL/MySQL
- [ ] Configure proper SSL/TLS
- [ ] Set up authentication/authorization
- [ ] Configure production OpenAI API key
- [ ] Set up monitoring and alerting
- [ ] Configure backup strategy
- [ ] Set up CI/CD pipeline
- [ ] Review and update security settings

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SERVER_PORT` | Server port | 8081 |
| `SPRING_AI_OPENAI_API_KEY` | OpenAI API key | - |
| `SPRING_DATASOURCE_URL` | Database URL | jdbc:h2:mem:troubleshooting |
| `SPRING_DATASOURCE_USERNAME` | Database username | sa |
| `SPRING_DATASOURCE_PASSWORD` | Database password | - |

### Kubernetes Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: agentic-troubleshooting
spec:
  replicas: 3
  selector:
    matchLabels:
      app: agentic-troubleshooting
  template:
    metadata:
      labels:
        app: agentic-troubleshooting
    spec:
      containers:
      - name: app
        image: agentic-troubleshooting:latest
        ports:
        - containerPort: 8081
        env:
        - name: SPRING_AI_OPENAI_API_KEY
          valueFrom:
            secretKeyRef:
              name: openai-secret
              key: api-key
        - name: SPRING_DATASOURCE_URL
          value: jdbc:postgresql://postgres-service:5432/troubleshooting
```

---

## 🤝 Contributing

We welcome contributions! Please follow these guidelines:

### Contribution Workflow

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Style

- Follow Java coding conventions
- Use meaningful variable and method names
- Add Javadoc comments for public APIs
- Write unit tests for new features
- Keep methods small and focused

### Pull Request Checklist

- [ ] Code follows project style guidelines
- [ ] Tests pass locally
- [ ] Documentation updated
- [ ] Commit messages are clear
- [ ] No merge conflicts

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

```
MIT License

Copyright (c) 2024 Agentic Troubleshooting System

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## 📞 Contact

- **Author**: [Shwetang](https://github.com/shwetang007)
- **Repository**: https://github.com/shwetang007/agentic-troubleshooting-system
- **Issues**: https://github.com/shwetang007/agentic-troubleshooting-system/issues

---

## 🙏 Acknowledgments

- [Spring Boot](https://spring.io/projects/spring-boot) - The underlying framework
- [Spring AI](https://spring.io/projects/spring-ai) - AI integration library
- [OpenAI](https://openai.com/) - GPT-4o API
- [Mermaid](https://mermaid.js.org/) - Diagram generation

---

## 📚 Additional Resources

- [Spring Boot Documentation](https://docs.spring.io/spring-boot/docs/current/reference/html/)
- [Spring AI Documentation](https://docs.spring.io/spring-ai/reference/)
- [OpenAI API Documentation](https://platform.openai.com/docs)
- [Kubernetes Documentation](https://kubernetes.io/docs/)

---

## 🗺️ Roadmap

### Phase 1: Foundation ✅
- [x] Core agent orchestration
- [x] Tool system
- [x] Incident management
- [x] Safety controls
- [x] Web UI

### Phase 2: Integration (In Progress)
- [ ] Real Kubernetes client integration
- [ ] Prometheus metrics integration
- [ ] ELK log aggregation
- [ ] Slack/Teams notifications

### Phase 3: Advanced Features
- [ ] Multi-agent collaboration
- [ ] Vector database for semantic search
- [ ] Automated incident prediction
- [ ] Real-time alert correlation

### Phase 4: Enterprise
- [ ] Multi-tenant support
- [ ] RBAC and SSO integration
- [ ] Audit log export
- [ ] Compliance reporting

---

<div align="center">

**Built with ❤️ using Java, Spring Boot, and AI**

[⬆ Back to Top](#-agentic-troubleshooting-system)

</div>
