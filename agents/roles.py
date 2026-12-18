"""A team of role-based agents described as data: every role has a job, a reason to exist, a mode and an improvement log.

The idea: instead of one do-everything assistant, split the work into named roles. A role is a frozen record, so it
can be listed, reviewed and put in a prompt without any code running. All roles share one improvement rule, so none
of them can quietly rewrite itself.
"""
from __future__ import annotations

from dataclasses import dataclass

IMPROVEMENT_RULE = ("Measure -> find a weakness -> propose a better version -> test it on past data -> run it live "
                    "in a locked test -> promote it only with the owner's approval. Nobody rewrites itself.")


@dataclass(frozen=True)
class Role:
    key: str
    name: str
    department: str
    job: str
    why: str
    log: tuple[tuple[str, str], ...] = ()      # (date, entry), newest first
    next_step: str = ""
    mode: str = "support"                      # support | research | dry-run | live


TEAM: tuple[Role, ...] = (
    Role("manager", "Overall Manager", "Management",
         "Chief of staff: a daily briefing, knows what everyone is doing, brings the decisions that need the owner.",
         "So the owner can see how the work is going without opening every report.",
         log=(("2026-01-02", "Daily briefing live: every role reports once a morning."),),
         next_step="Keep the briefing short and self-contained."),
    Role("research", "Research Analyst", "Research",
         "Screens new ideas against a written quality bar and files the results, rejections included.",
         "So the queue holds few, well-argued ideas instead of many weak ones.",
         mode="research",
         next_step="Screen the next batch of ideas with the hypothesis-screen skill."),
    Role("reviewer", "Independent Reviewer", "Quality",
         "Reads code line by line against the written rules before anything is run for real. Not the author.",
         "A second pair of eyes catches what the author's belief hides.",
         next_step="Review the next change set before it is locked."),
    Role("ops", "Operations", "Operations",
         "Keeps services running: monitoring, nightly test runs, backups and the alerts that report on them.",
         "So a silent failure is noticed the next morning, not weeks later.",
         next_step="Confirm the nightly suite status is read by the daily audit."),
)


def by_key(key: str) -> Role:
    for r in TEAM:
        if r.key == key:
            return r
    raise KeyError(key)
