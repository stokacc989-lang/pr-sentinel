"""PR Sentinel — a deterministic, LLM-free PR triage & review agent.

Track: Agentware T5 Developer Workflow.
Trigger: a pull request opens. The agent reads the diff, runs the tests,
flags the risky change, leaves line comments and pushes the trivial fixes
itself — with no human in the loop and no LLM in the decision path.
"""

__version__ = "0.1.0"
