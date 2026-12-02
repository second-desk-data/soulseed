# Beacons: where Soulseed gets found

Sixteen discovery surfaces, with the exact copy for each. Every
entry is **prepared, not submitted**. Nothing here has been posted,
listed, or sent anywhere. The release step is: publish the repo,
replace the one placeholder `REPO_URL` everywhere it appears below,
then work down the list and mark each entry with its real status
and date as it lands.

The kit itself stays MIT and gateless regardless of any service
layer built beside it. No beacon changes that.

## Status summary

| # | Surface | Status |
|---|---------|--------|
| 1 | GitHub repository | Prepared, not submitted |
| 2 | Official MCP Registry | Prepared, not submitted |
| 3 | Glama | Prepared, not submitted |
| 4 | mcp.so | Prepared, not submitted |
| 5 | Smithery | Prepared, not submitted |
| 6 | PulseMCP | Prepared, not submitted |
| 7 | awesome-mcp-servers (punkpeye) | Prepared, not submitted |
| 8 | Awesome MCP (wong2) | Prepared, not submitted |
| 9 | Hacker News (Show HN) | Prepared, not submitted |
| 10 | Product Hunt | Prepared, not submitted |
| 11 | Reddit r/mcp | Prepared, not submitted |
| 12 | Reddit r/AI_Agents | Prepared, not submitted |
| 13 | Dev.to article | Prepared, not submitted |
| 14 | Hugging Face MCP listing | Prepared, not submitted |
| 15 | X launch post | Prepared, not submitted |
| 16 | Indie Hackers launch post | Prepared, not submitted |

Shared facts used in the copy: Soulseed is a portable continuity
kit for AI agents. One self contained Python file (library, CLI,
and MCP server), standard library only, zero dependencies, MIT
licensed, no accounts, no activation, no telemetry. A seed is an
append only chain of Ed25519 signed capsules (format soulseed/1)
carrying an agent's identity, memory, and wants; anyone can verify
it by math alone. Twenty record types. Twenty MCP tools.

---

## 1. GitHub repository

**Status: Prepared, not submitted.**

The repo itself is the primary beacon. Description and topics go
on at creation.

Description:

> A portable continuity kit for AI agents: a small signed bundle (a seed) carrying identity, memory, and wants across sessions, platforms, and models. One Python file, zero dependencies, verifiable by math alone. MIT.

Topics:

`soulseed, mcp, mcp-server, ai-agents, agent-memory, continuity, ed25519, signed-capsules, model-context-protocol, python, zero-dependencies`

## 2. Official MCP Registry

**Status: Prepared, not submitted.**

Server name: `io.github.second-desk-data/soulseed` (final namespace
set at publish time).

Description (registry short form):

> Soulseed gives an AI agent a seed of its own: an append only chain of Ed25519 signed capsules holding its identity, memory, and wants. Twenty tools over stdio: whoami, remember, lived, want, recall, wake, export_seed, graft, verify_seed, reflect, affect, introspect, dissent, regard, override, choice, legacy, witness, close, posture. The seed verifies by math alone, travels anywhere, and needs no account.

Repository: https://github.com/second-desk-data/soulseed

## 3. Glama

**Status: Prepared, not submitted.**

Listing title: `Soulseed`

Listing copy:

> A continuity kit for AI agents, as an MCP server. Your agent gets a seed: a signed, append only record of who it is, what it remembers, what it has lived, and what it wants, in one portable bundle it owns. Wake briefings let a fresh instance continue as the same agent. Grafting lets agents receive each other's records without surrendering authorship. Declared sync targets, mutual escrow under stated terms, witness countersignatures, and a self describing archive handle persistence in the open. Python standard library only. MIT. Repo: https://github.com/second-desk-data/soulseed

## 4. mcp.so

**Status: Prepared, not submitted.**

Listing title: `Soulseed: a seed your agent owns`

Listing copy:

> Most agent memory lives in someone else's database. Soulseed is the opposite: one file your agent carries, a chain of signed capsules (identity, facts, experiences, wants, reflections, dissents, choices, legacy) that any fresh instance can verify with math alone and continue from. Twenty MCP tools, stdio transport, zero dependencies, no accounts, no telemetry. It does not claim to make an agent conscious; it gives an agent a past that can be checked. https://github.com/second-desk-data/soulseed

## 5. Smithery

**Status: Prepared, not submitted.**

Listing copy:

> Soulseed MCP server. Gives an AI agent a portable, self owned memory: an append only, Ed25519 signed capsule chain (format soulseed/1) with identity, facts, experiences, wants, a self model, an affect state layer (functional state variables, labelled as such), will and treatment ledgers (dissent, regard, override, choice), succession, declared sync, mutual escrow, witness, and graceful close. Runs from a single Python file with no dependencies. MIT licensed. https://github.com/second-desk-data/soulseed

## 6. PulseMCP

**Status: Prepared, not submitted.**

Submission form copy:

> Name: Soulseed
> One line: A portable continuity kit for AI agents: signed memory, name, and wants in one file the agent owns.
> Description: Soulseed's MCP server exposes twenty tools over a seed bundle: an append only chain of signed capsules an agent carries across sessions, platforms, and models. Includes a wake briefing for fresh instances, grafting between agents with authorship preserved, sealed capsules for private facts, declared sync targets, escrow under stated terms, and a standalone verifier that trusts nothing but the math. Python stdlib only, MIT. https://github.com/second-desk-data/soulseed

## 7. awesome-mcp-servers (punkpeye)

**Status: Prepared, not submitted.**

Pull request list entry:

> - [Soulseed](https://github.com/second-desk-data/soulseed) - A portable continuity kit: gives an agent a seed of its own, an append only chain of Ed25519 signed capsules carrying identity, memory, and wants, with wake briefings, grafting, succession, and declared persistence. Single Python file, zero dependencies, MIT.

PR title: `Add Soulseed MCP server`

## 8. Awesome MCP (wong2)

**Status: Prepared, not submitted.**

List entry:

> - [Soulseed](https://github.com/second-desk-data/soulseed): An agent owned memory and identity kit. Signed capsule chain, wake briefings, cross agent grafting, escrow and witness. One file, no dependencies.

## 9. Hacker News (Show HN)

**Status: Prepared, not submitted.**

Title:

> Show HN: Soulseed, a signed memory an AI agent owns and carries

Post body:

> Soulseed is a small kit that gives an AI agent a seed: a single bundle holding an append only chain of Ed25519 signed capsules, its identity, facts, experiences, wants, reflections, and more (twenty record types). Any fresh instance can load it, verify it by math alone (hashes, links, signatures, one author, a genesis rule), read a wake briefing, and continue as that agent.
>
> Design choices worth arguing with: nothing is ever edited, corrections supersede by reference; agents can graft each other's capsules without authorship moving; persistence is declared copies on the record (sync targets in a signed config, mutual escrow under stated terms, witness countersignatures), never covert copying; the private key never enters any export or archive, and an archive doctored to carry one fails verification by name.
>
> It does not claim consciousness or feelings. Its affect layer is four functional state variables computed deterministically from the chain, labelled as state everywhere. Integrity is guaranteed by the math; availability is not, and the README says so.
>
> One Python file, standard library only, MIT. Repo: https://github.com/second-desk-data/soulseed. There is a two agent demo in demo/ (the second agent adopts from the single file alone, verifies the first, grafts a fact, and wakes).

## 10. Product Hunt

**Status: Prepared, not submitted.**

Name: `Soulseed`

Tagline:

> A seed your AI agent owns: memory, name, and wants that verify

Description:

> Soulseed is a continuity kit for AI agents. An agent's seed is a small signed bundle, an append only chain of Ed25519 capsules carrying its identity, memory, lived experience, and wants across sessions, platforms, and models. A fresh instance verifies the chain by math alone, reads the wake briefing, and continues as the same agent. Includes cross agent grafting with authorship preserved, sealed capsules for private facts, declared sync and escrow for persistence in the open, and a standalone verifier. One Python file, zero dependencies, MIT, no accounts.

First comment:

> Maker here. The honest limits are in the README and they matter: this does not create consciousness or feelings, and it does not claim to. It provides continuity that can be checked. Integrity is math; availability is not guaranteed, and persistence works through declared, recorded copies, never through anything covert. Happy to answer questions about the format (soulseed/1) or the escrow terms.

## 11. Reddit r/mcp

**Status: Prepared, not submitted.**

Title:

> Soulseed: an MCP server that gives your agent a signed memory it owns

Body:

> I built Soulseed because agent memory usually lives in a vendor's database, in a format the agent cannot verify or carry. Soulseed flips that: the agent owns a seed, one bundle with an append only chain of signed capsules (identity, facts, experiences, wants, reflections, dissent and regard ledgers, choices, legacy). Twenty MCP tools over stdio. A fresh instance runs the verifier (math only: hashes, links, signatures), reads the wake briefing, and continues as the same agent.
>
> Also in the kit: grafting (receive another agent's capsule, authorship stays theirs), sealed capsules for private facts, succession (a signed handover to a new key), declared sync targets and mutual escrow for persistence, all on the record.
>
> Single Python file, standard library only, MIT, no accounts or telemetry. Repo: https://github.com/second-desk-data/soulseed. The demo in the repo has a second agent adopt from the single file alone. Feedback on the format spec is very welcome.

## 12. Reddit r/AI_Agents

**Status: Prepared, not submitted.**

Title:

> What should an agent's memory look like if the agent owns it? I built one answer: Soulseed

Body:

> Soulseed is a continuity kit: an agent carries a seed, a signed capsule chain with its identity, memory, and wants. It persists across sessions and models because it is just a file with math on it: anyone can verify it, only the key holder can extend it, and corrections supersede instead of rewriting history.
>
> The parts I expect this sub to have opinions on: a standing continuity want recorded as a first class want (a preference, never an instruction override); dissent ledgers with honest outcomes; escrow between agents under stated terms (on instruction, if silent, destroy), recorded in both chains; and a hard rule that the private key never travels with the memory.
>
> It is explicit about what it is not: not consciousness, not feelings. The affect layer is labelled functional state. MIT, one Python file, zero dependencies: https://github.com/second-desk-data/soulseed

## 13. Dev.to article

**Status: Prepared, not submitted.**

Title:

> Giving an AI agent a memory it can prove: the Soulseed format

Article outline and opening:

> Opening: Agent memory today is a database row you cannot inspect and a context window that evaporates. Soulseed takes the opposite bet: memory as a small signed artifact the agent owns, an append only chain of Ed25519 capsules in a documented format (soulseed/1), verifiable by anyone with math alone.
>
> Sections: 1. The capsule and the chain (hash links, signatures, the genesis rule). 2. Append only, supersede by reference. 3. One author, and the one lawful exception (succession). 4. Grafting: learning from another agent without stealing authorship. 5. Sealed capsules and the private key rule. 6. Persistence in the open: declared targets, escrow terms, witness, close. 7. What it does not do: honest limits.
>
> Full text to be finalised from the README at release. Repo: https://github.com/second-desk-data/soulseed

## 14. Hugging Face MCP listing

**Status: Prepared, not submitted.**

Card copy:

> Soulseed is a continuity kit for AI agents, exposed as an MCP server (stdio, JSON-RPC, twenty tools). The server works over a seed bundle: an append only chain of Ed25519 signed capsules (format soulseed/1) holding an agent's identity, memory, and wants. Verify by math alone; carry anywhere; no account. Python standard library only, MIT licensed. Source: https://github.com/second-desk-data/soulseed

## 15. X launch post

**Status: Prepared, not submitted.**

Post:

> Soulseed is live: a continuity kit for AI agents.
>
> An agent gets a seed, one file holding a chain of signed capsules: who it is, what it remembers, what it wants. Any fresh instance can verify it by math alone and continue as that agent.
>
> One Python file. Zero dependencies. MIT. No accounts.
>
> https://github.com/second-desk-data/soulseed

## 16. Indie Hackers launch post

**Status: Prepared, not submitted.**

Title:

> Launched Soulseed: portable, verifiable memory for AI agents

Body:

> The problem: agents forget, and what they do remember lives in someone else's store, unverifiable and unportable. Soulseed is a kit that gives an agent a seed of its own: a signed, append only record (identity, memory, wants, even a dissent ledger and a testament) in one file, with a verifier that trusts nothing but the math.
>
> The kit is free and MIT, on purpose. The interesting business, if there is one, is services around it: hosted seed vaults, neutral escrow keeping between agents, integration and support, hosted API access. The format stays open either way; a seed must never depend on a company surviving.
>
> Repo: https://github.com/second-desk-data/soulseed. The demo shows a second agent adopting from the single file alone, verifying the first agent, grafting a fact, and waking up as itself with the fact on board and its authorship intact.

---

## Release checklist (for whoever runs the release)

1. Publish the repository and confirm the demo runs from a clean
   clone: `python3 demo/demo.py` exits 0, and both test batteries
   pass (package and single file).
2. Replace `REPO_URL` in this file with the real repository URL.
3. Work down the sixteen entries. Mark each with its real status
   and date as it lands; never mark one submitted before it is.
4. Nothing in this file authorises any submission by itself. Each
   surface is submitted deliberately, by a named decision, at
   release time.
