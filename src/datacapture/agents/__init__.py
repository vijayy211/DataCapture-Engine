"""The agents. Each has ONE job, its own tools and its own answer format.

    row picker   repair/pick_row.py          which of several rows is ours?
    reviewer     agents/reviewer.py          is this (still) the right data?
    repairer     repair/config_heal.py       which YAML value makes it work again?
    builder      agents/builder.py           a filled form -> a new, tested YAML

Not an agent but one direct question: agents/reader.py, for llm_dependency: high.

They share llm/agent.py (the loop) and agents/workbench.py (the tools). None of
them writes a file or publishes: they answer, and the engine checks and decides.
"""
