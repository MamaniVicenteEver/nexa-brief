"""Atlas catalog contracts exposed by the shared storyboard validator."""
from src.core.agente.designs import rough_catalog

def public_catalog():
    return rough_catalog.public_catalog("atlas")
