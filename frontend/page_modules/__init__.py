"""
pages/__init__.py
-----------------
Page modules for the Semaflow dashboard.
Each page is self-contained and organized.
"""

from .landing import render_landing
from .overview import render_overview
from .bootstrap import render_bootstrap
from .cluster import render_cluster
from .gitlab import render_gitlab
from .sonarqube import render_sonarqube
from .argocd import render_argocd
from .longhorn import render_longhorn
from .monitoring import render_monitoring
from .projects import render_projects
from .settings import render_settings

__all__ = [
    'render_landing',
    'render_overview',
    'render_bootstrap',
    'render_cluster',
    'render_gitlab',
    'render_sonarqube',
    'render_argocd',
    'render_longhorn',
    'render_monitoring',
    'render_projects',
    'render_settings',
]
