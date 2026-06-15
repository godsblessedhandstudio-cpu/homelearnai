# RAG Overview

This document explains what Retrieval-Augmented Generation (RAG) is, how it
could fit this Laravel + Supabase application, and — importantly — when **not**
to reach for it. It is a conceptual overview, not an implementation. No RAG
system currently exists in the codebase.

## Table of Contents
1. [What RAG Is](#what-rag-is)
2. [The Pipeline](#the-pipeline)
3. [How It Maps to This Stack](#how-it-maps-to-this-stack)
4. [Common Pitfalls](#common-pitfalls)
5. [RAG vs. a Large Context Window](#rag-vs-a-large-context-window)
6. [RAG for a CLI / Coding Agent](#rag-for-a-cli--coding-agent)
7. [Memory vs. Retrieval for Agent Rules & Patterns](#memory-vs-retrieval-for-agent-rules--patterns)
8. [Recommended Next Steps](#recommended-next-steps)

## What RAG Is

RAG is a pattern for getting an LLM to answer using *your* data instead of only
what it learned in training. Rather than fine-tuning a model, you:

1. **Retrieve** — given a user's question, find the most relevant chunks of your
   own content (curriculum, lesson notes, a child's history).
2. **Augment** — insert those chunks into the prompt as context.
3. **Generate** — ask the model to answer *using only that context*, with
   citations.

The model stays general-purpose; your knowledge base is swapped in per request.
Change a document and the next answer reflects it immediately — no retraining.

## The Pipeline

**Indexing (offline, once per document):**
- Split documents into chunks (~500–1000 tokens).
- Embed each chunk into a vector with an embedding model.
- Store vectors + original text in a vector store.

**Query time (per request):**
- Embed the user's question → find the nearest chunks (cosine similarity),
  often combined with keyword/full-text search ("hybrid search").
- Optionally re-rank the top candidates.
- Insert the best few into the prompt and call the model.

```
┌──────────────┐   embed    ┌──────────────┐   store   ┌──────────────┐
│  Documents   │ ─────────▶ │   Chunks +   │ ────────▶ │ Vector store │
│ (curriculum) │            │   vectors    │           │  (pgvector)  │
└──────────────┘            └──────────────┘           └──────┬───────┘
                                                              │ nearest-k
┌──────────────┐   embed    ┌──────────────┐   prompt   ┌─────▼───────┐
│ User question│ ─────────▶ │ query vector │ ─────────▶ │   Claude    │
└──────────────┘            └──────────────┘  + chunks  │ (generation)│
                                                        └─────────────┘
```

## How It Maps to This Stack

- **Vector store is already available.** Supabase ships `pgvector`. A RAG
  feature would add a `vector` column to a table of content chunks and query
  with the `<=>` cosine-distance operator — no new infrastructure.
- **Useful applications:** parent/child Q&A over their own curriculum ("what did
  we cover on fractions?"), surfacing related topics, generating review
  questions grounded in a child's actual materials, or answering against an
  external educational-standards knowledge base.
- **Generation step → Claude.** Use the official Anthropic PHP SDK
  (`composer require anthropic-ai/sdk`), default model `claude-opus-4-8`. RAG is
  fundamentally a *prompting* pattern: retrieved chunks go in the `system` or
  user message with an instruction to answer only from them and cite sources.
- **Embeddings are a separate model.** Anthropic does not provide an embeddings
  endpoint. Use a dedicated embedding model (e.g. Voyage AI, or an open model)
  for the retrieval step, and Claude for generation.

## Common Pitfalls

- **Chunking matters more than the model.** Bad chunk boundaries → bad
  retrieval → confident wrong answers.
- **Grounding / citations.** Instruct the model to say "I don't know" when the
  context lacks the answer, and to cite which chunk it used. This is what
  separates RAG from a chatbot that hallucinates.
- **Index staleness.** A vector index goes stale the moment underlying content
  changes; plan for re-indexing on writes.

## RAG vs. a Large Context Window

Claude Opus 4.8 has a **1M-token context window**. If the knowledge base for a
given query is small (one child's curriculum, a handful of documents), you can
often put *everything* in the prompt with prompt caching and skip the vector
store entirely. RAG earns its complexity when the corpus is too big to fit or
spans many documents to search across.

## RAG for a CLI / Coding Agent

RAG is usually the **wrong** tool for a CLI coding agent that works over a
codebase. Such agents (e.g. Claude Code) retrieve context with **agentic
search** — running `grep`, `glob`, and `read` on demand and following references
— rather than embedding the codebase. For code this tends to beat RAG:

- **Precision** — `grep` finds the exact symbol; embedding similarity returns
  approximately-related chunks that can miss the real definition.
- **Freshness** — live tools read the file as it is now; a vector index goes
  stale on every edit.
- **Structure** — chunking cuts functions in half and drops import context.
- **Multi-hop reasoning** — the agent reads a file, sees what it references, and
  reads that next; one-shot retrieval cannot.

What actually improves such an agent, in rough order of impact:

1. **A `CLAUDE.md`** at the repo root — conventions, architecture, commands.
2. **Skills** — task-specific instructions loaded on demand (folder +
   `SKILL.md`).
3. **MCP servers** — connect the agent to live external systems (structured,
   live retrieval rather than embedding-based).
4. **Tool search** — let the agent discover relevant tools instead of loading
   every schema.

RAG *does* help a CLI agent when the knowledge is **large, external, and
relatively static** — documentation sets, internal wikis, historical tickets,
runbooks. In that case, expose RAG **as an MCP tool** (e.g. a `search_docs` tool
backed by a vector store) so the agent *chooses* to call it, rather than bolting
RAG onto its core code-retrieval loop.

## Memory vs. Retrieval for Agent Rules & Patterns

A common goal is to make a coding agent "remember my rules and patterns." It is
tempting to reach for RAG, but **retrieval and memory are different things**, and
for rules/patterns RAG is usually the wrong fit:

- **Retrieval (RAG)** finds chunks *similar to the current query*. A rule is only
  applied if the question happens to be semantically close to it — unreliable for
  rules that should *always* hold.
- **Memory** is durable, writable state the agent carries forward by default.
  That is what "remember" actually means.

For an agent like Claude Code, the right mechanisms, in order of impact:

| Mechanism | What it is | Best for |
|---|---|---|
| **`CLAUDE.md`** | Auto-loaded into context every session. Project root for shared rules; `~/.claude/CLAUDE.md` for personal/desktop-wide style across all projects. | The default. Conventions, architecture, commands, "always do X." |
| **Memory tool** | A `/memories` directory the agent reads/writes; persists across sessions and the agent updates it itself. | Accumulating patterns over time rather than writing them all up front. |
| **Skills** | A folder with a `SKILL.md`; the short description sits in context, full file loads on demand. | Larger, situational patterns ("how we write migrations") you don't want in every prompt. |
| **Hooks** | Harness-executed commands on lifecycle events (configured in settings). | Rules that must *always* run (format, lint, block a dangerous command) — enforcement, not just memory. This project already uses hooks. |

**Where RAG still fits:** only when the rule/pattern library is *large* — hundreds
of documented conventions, a sizeable internal style guide — and you want to pull
in only the relevant slice per task. Then expose it as a `search_patterns` **MCP
tool** backed by a vector store, so the agent *chooses* to call it. For anything
that fits comfortably in a `CLAUDE.md`, that is a lot of machinery for no benefit.

## Recommended Next Steps

- For **app features** (Q&A over curriculum): prototype with `pgvector` + a
  Laravel service + a Claude generation endpoint. Start with a single content
  type and hybrid (vector + full-text) retrieval.
- For a **CLI/coding agent**: invest in `CLAUDE.md`, skills, and MCP servers
  first; add a RAG-backed MCP tool only for large external knowledge bases.
- For a **small corpus**: skip RAG — use the large context window with prompt
  caching.
