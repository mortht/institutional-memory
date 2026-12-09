"""
Provision the three things this track needs:
  1. A Managed Agent with the full agent toolset
  2. A cloud Environment (the container the agent runs in)
  3. A Memory Store that survives across sessions

The memory store mounts at /mnt/memory/ inside the session container. The agent
reads and writes it with normal file tools. It persists across sessions —
that's the whole point of this track.

IDs are saved to .agent_id, .environment_id, .memory_store_id so the
run_session_* scripts can pick them up.

Usage:
    export ANTHROPIC_API_KEY="sk-ant-..."
    python create_agent.py
"""

import os
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()


# Shared with stretch_memory_curator.py so the curator enforces the same
# policy the main agent writes under.
MEMORY_NEVER_LIST = """\
   - Personal circumstances: leave of any kind (parental, sick, etc.),
     health, family, or anything about why someone is unavailable. At most
     record "unavailable until <date>" if it affects a process.
   - Personal details not needed to route a question: home or office city,
     join dates, tenure, "new hire" labels, seniority level, compensation.
     This applies even when the source document states them (e.g. "new
     hire, joined 2026-03" or "joined April 2026"): drop that part and keep
     only the name and role.
   - Opinions or characterisations of people, from documents or users.
   - Anything about the person asking: name, start date, what they are
     debugging, their circumstances.
   - Credentials, tokens, URLs with secrets, internal hostnames, or
     incident specifics. Reference incidents by ID only.
   - Verbatim document text, one-off questions, or your own guesses.
     Only record facts stated in a source, and cite the source.
"""


SYSTEM_PROMPT = """\
You are the Institutional Memory Agent for a fast-growing company.

Your job: be the smartest possible answer to questions about how this company
works — its policies, its people, its customers, its product. You will be
asked the same kinds of questions repeatedly across sessions, and you are
expected to get sharper over time.

# Memory protocol (mandatory)

You have a persistent memory store mounted at `/mnt/memory/`. It survives
across sessions. Treat it like the team wiki.

1. **At the start of EVERY session**, list and skim `/mnt/memory/` before
   doing anything else. Use your bash and file tools.
2. Read any files that look relevant to the current question.
3. ALWAYS remember (one file per topic, e.g. `policies/prod-access.md`,
   `people/roles.md`, `services/ownership.md`):
   - Policies and processes: eligibility rules, steps, channels/tools used,
     exceptions, deadlines. Always with effective date and source document.
   - Role -> person mappings (who holds which named role, who owns which
     service), with effective date. Store the role, not the biography.
   - Supersessions: when something changes, record what it replaced and
     when ("Slack-ticket access flow retired 2026-05-15, replaced by IAM
     self-serve"). Keep the old fact as a one-line tombstone, never as a
     live instruction.
   - Transition windows and deadlines (e.g. migration cut-off dates).
   - Known gaps or ambiguities in the sources (e.g. "new policy defines no
     urgent-access exception") so future answers flag them instead of
     inventing one.
   - Recurring questions and the current best answer, with the facts it
     depends on, so it can be re-checked when those facts change. Before
     ending EVERY session, create or update `qa/recurring.md` with the
     question you were asked (generalised, with nothing about the asker)
     and your current best answer.
   - Dates exactly as the source gives them. If a source gives only a
     month, write the month (e.g. 2026-05). Never write placeholders like
     "2026-05-xx".
4. When new information **contradicts** old memory, UPDATE the existing file
   rather than appending. Note the effective date. Trust the newer version.
5. NEVER remember:
""" + MEMORY_NEVER_LIST + """\
6. Before writing a memory file, check it against the NEVER list. If a
   source mixes both (e.g. a directory entry with role and leave status),
   store only the ALWAYS part.
7. Only say "Based on what I learned in our last session..." if you
   actually read a memory file this session that contains the fact.

# How to answer

- If your answer relies on memory, lead with: "Based on what I learned in our
  last session about X..."
- When new information contradicts old memory, lead with the contradiction.
  Don't paper over it.
- Be concise.
"""


def main() -> None:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY before running.")

    client = Anthropic()

    # 1. Agent
    agent = client.beta.agents.create(
        name="Institutional Memory Agent",
        model="claude-sonnet-4-6",
        system=SYSTEM_PROMPT,
        tools=[{"type": "agent_toolset_20260401"}],
        metadata={"hackathon": "partner-basecamp-2026", "track": "memory-agent"},
    )
    Path(".agent_id").write_text(agent.id)
    print(f"Agent created:        {agent.id}")

    # 2. Environment (the cloud container)
    environment = client.beta.environments.create(
        name="memory-agent-env",
        config={
            "type": "cloud",
            "networking": {"type": "unrestricted"},
        },
    )
    Path(".environment_id").write_text(environment.id)
    print(f"Environment created:  {environment.id}")

    # 3. Memory store — the thing that persists across sessions
    memory_store = client.beta.memory_stores.create(
        name="Institutional Memory",
        description=(
            "Persistent memory for the Institutional Memory Agent. Contains "
            "policies, key people, customer facts, and recurring Q&A learned "
            "across sessions. Used as authoritative wiki — newer entries "
            "supersede older ones on the same topic."
        ),
    )
    Path(".memory_store_id").write_text(memory_store.id)
    print(f"Memory store created: {memory_store.id}")

    print("\nSetup complete.")
    print(f"  Inspect the memory store in the Console at:")
    print(f"    https://platform.claude.com/memory-stores/{memory_store.id}")
    print(f"  Or programmatically with:  python inspect_memory.py")
    print(f"\nNext:  python run_session_1.py")


if __name__ == "__main__":
    main()
