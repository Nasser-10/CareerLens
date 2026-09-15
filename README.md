# CareerLens AI

CareerLens AI is an AI-powered career intelligence platform designed to turn a CV into an actionable career profile.

## Core product flow

```text
CV Upload
   ↓
CV Parsing
   ↓
Structured Candidate Profile
   ↓
Target Position
   ↓
Career Evaluation
   ↓
Skill Gap Analysis
   ↓
Job Discovery
   ↓
Candidate-specific Job Matching
   ↓
Career Assistant
```

## Candidate-specific job matching

Jobs are **not** matched simply because they have the same title as the target position.

The matching engine compares each job with the CV profile and considers:
- Extracted skills
- Required job skills
- Candidate experience
- Required experience
- Matched vs missing capabilities

A final match score is calculated for each opportunity.

## Current implementation

- FastAPI backend
- Streamlit frontend
- PDF/DOCX parsing
- Structured CV extraction
- Position-specific evaluation
- Junior / Mid-Level / Senior classification
- Skill-gap analysis
- Candidate-specific job matching engine
- LangGraph workflow foundation
- Responsive dark professional UI
- CSS animations and glass-style panels

## Roadmap

### Phase 2
- LLM-based CV extraction with structured output
- LangChain prompt architecture
- Full LangGraph multi-agent workflow
- RAG knowledge base for role requirements

### Phase 3
- Job-source connectors
- Job normalization and deduplication
- Candidate-specific live job ranking
- Job market skill analytics

### Phase 4
- PostgreSQL
- Persistent profiles and chat sessions
- Career assistant memory
- Advanced dashboard

### Phase 5
- Docker / Docker Compose
- Production configuration
- Tests, observability, security, deployment
