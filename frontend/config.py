"""
config.py
---------
Configuration management for the Semaflow dashboard.
Centralizes all configuration settings in one place.
"""

from dataclasses import dataclass
from typing import Optional
import os


@dataclass
class AppConfig:
    """Main application configuration."""
    
    # Application Info
    app_name: str = "Semaflow"
    app_subtitle: str = "Technical Operations"
    app_version: str = "v2.4.1"
    app_icon: str = "🛠️"
    
    # Page Configuration
    page_title: str = "Semaflow · Technical Operations"
    layout: str = "wide"
    initial_sidebar_state: str = "expanded"
    
    # Environment
    environment: str = "production"
    region: str = "EU-Central-1"
    debug_mode: bool = False


@dataclass
class APIConfig:
    """API endpoint configuration."""
    
    # API Settings
    base_url: str = "https://api.ops.internship.dev/v1"
    timeout: int = 10000  # milliseconds
    retry_attempts: int = 3
    
    # Authentication
    auth_token: Optional[str] = None
    
    @property
    def headers(self) -> dict:
        """Get request headers with authentication."""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": f"Semaflow-Dashboard/{AppConfig.app_version}"
        }
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        return headers


@dataclass
class ServiceEndpoints:
    """Service endpoint URLs."""
    
    # Kubernetes & Infrastructure
    kubernetes_api: str = "https://k8s.ops.internship.dev"
    
    # GitLab
    gitlab_url: str = "https://gitlab.ops.internship.dev"
    gitlab_api: str = "https://gitlab.ops.internship.dev/api/v4"
    
    # SonarQube
    sonarqube_url: str = "https://sonar.ops.internship.dev"
    sonarqube_api: str = "https://sonar.ops.internship.dev/api"
    
    # ArgoCD
    argocd_url: str = "https://argocd.ops.internship.dev"
    argocd_api: str = "https://argocd.ops.internship.dev/api/v1"
    
    # Longhorn
    longhorn_url: str = "https://longhorn.ops.internship.dev"
    
    # Monitoring
    grafana_url: str = "https://grafana.ops.internship.dev"
    prometheus_url: str = "https://prometheus.ops.internship.dev"
    prometheus_api: str = "https://prometheus.ops.internship.dev/api/v1"


@dataclass
class UIConfig:
    """UI/UX configuration."""
    
    # Pagination
    default_page_size: int = 20
    max_page_size: int = 100
    
    # Refresh Intervals (seconds)
    metrics_refresh_interval: int = 30
    logs_refresh_interval: int = 10
    status_refresh_interval: int = 60
    
    # Display Settings
    show_debug_info: bool = False
    enable_animations: bool = True
    compact_mode: bool = False
    
    # Chart Settings
    default_chart_height: int = 260
    default_time_range: str = "1h"
    available_time_ranges: list = None
    
    def __post_init__(self):
        if self.available_time_ranges is None:
            self.available_time_ranges = ["1h", "6h", "24h", "7d", "30d"]


@dataclass
class NotificationConfig:
    """Notification preferences."""
    
    # Slack Integration
    slack_enabled: bool = True
    slack_webhook_url: Optional[str] = None
    slack_channel: str = "#ops-alerts"
    
    # Email Notifications
    email_enabled: bool = False
    email_digest_enabled: bool = False
    email_recipients: list = None
    
    # Alert Thresholds
    critical_cpu_threshold: float = 90.0
    critical_memory_threshold: float = 85.0
    critical_disk_threshold: float = 90.0
    
    def __post_init__(self):
        if self.email_recipients is None:
            self.email_recipients = []


@dataclass
class SecurityConfig:
    """Security settings."""
    
    # Session Management
    session_timeout: int = 3600  # seconds (1 hour)
    require_authentication: bool = True
    
    # Password Policy
    min_password_length: int = 8
    require_special_chars: bool = True
    
    # Rate Limiting
    max_requests_per_minute: int = 100
    
    # CORS
    allowed_origins: list = None
    
    def __post_init__(self):
        if self.allowed_origins is None:
            self.allowed_origins = ["*"]


# Global Configuration Instances
app_config = AppConfig()
api_config = APIConfig()
service_endpoints = ServiceEndpoints()
ui_config = UIConfig()
notification_config = NotificationConfig()
security_config = SecurityConfig()


def load_config_from_env():
    """Load configuration from environment variables."""
    
    # Application
    app_config.environment = os.getenv("SEMAFLOW_ENV", app_config.environment)
    app_config.debug_mode = os.getenv("SEMAFLOW_DEBUG", "false").lower() == "true"
    
    # API
    api_config.base_url = os.getenv("API_BASE_URL", api_config.base_url)
    api_config.auth_token = os.getenv("API_AUTH_TOKEN", api_config.auth_token)
    
    # Services
    service_endpoints.gitlab_url = os.getenv("GITLAB_URL", service_endpoints.gitlab_url)
    service_endpoints.argocd_url = os.getenv("ARGOCD_URL", service_endpoints.argocd_url)
    service_endpoints.prometheus_url = os.getenv("PROMETHEUS_URL", service_endpoints.prometheus_url)
    
    # Notifications
    notification_config.slack_webhook_url = os.getenv("SLACK_WEBHOOK_URL", notification_config.slack_webhook_url)


def get_config_summary() -> dict:
    """Get a summary of current configuration (for debugging)."""
    return {
        "app": {
            "name": app_config.app_name,
            "version": app_config.app_version,
            "environment": app_config.environment,
            "region": app_config.region,
        },
        "api": {
            "base_url": api_config.base_url,
            "timeout": api_config.timeout,
        },
        "services": {
            "gitlab": service_endpoints.gitlab_url,
            "argocd": service_endpoints.argocd_url,
            "prometheus": service_endpoints.prometheus_url,
        },
        "ui": {
            "page_size": ui_config.default_page_size,
            "refresh_interval": ui_config.metrics_refresh_interval,
        }
    }


# Load configuration on module import
load_config_from_env()
