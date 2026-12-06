# Travel-Genie — Agent Framework Evaluation

## Objective

Select the most suitable agent orchestration framework for Travel-Genie.

## Framework candidates

1. Microsoft Agent Framework
2. CrewAI
3. AutoGen

## Evaluation criteria

| Criterion | Weight |
|---|---:|
| Multi-agent orchestration | 15% |
| MCP integration | 15% |
| Human-in-the-Loop | 20% |
| Persistent state and recovery | 15% |
| Structured workflows | 10% |
| External API integration | 10% |
| Testing and debugging | 10% |
| Development complexity | 5% |

## Proof of Concept

Build the same travel itinerary approval workflow using each framework.

### Workflow

1. Accept a travel request.
2. Extract structured requirements.
3. Invoke an attraction discovery tool.
4. Generate a proposed itinerary.
5. Pause for human approval.
6. Support approval, rejection and modification.
7. Resume execution.
8. Persist the final approved itinerary.

## Evaluation rules

- Use the same LLM model for all candidates.
- Use the same input and output schemas.
- Use the same mock external tool.
- Use the same test scenarios.
- Measure implementation complexity.
- Test workflow persistence and recovery.
- Record limitations and errors.

## Final selection

Do not select a framework until all candidates have been evaluated against the same requirements.

Record the final decision, technical justification, limitations and rejected alternatives here.