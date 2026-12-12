"""Errors shared by the agents."""


class AgentUnavailable(NotImplementedError):
    """The agent cannot run on this machine (missing key, locked account).

    It is a NotImplementedError so the loop's "fallback" mode uses a stand-in, as for an
    agent that is not written yet; "real" mode stops with the message.
    """
