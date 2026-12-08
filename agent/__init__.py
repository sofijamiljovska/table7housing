# Optional import of agent so standalone modules can be imported without google-adk installed
try:
    from . import agent
except ImportError:
    agent = None
