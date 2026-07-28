"""
ArgoCD Service - Generates deployment configuration files
"""
import os
import yaml
from pathlib import Path
from typing import Dict, Optional
from ..models import DeploymentConfig


class ArgoCDService:
    """Service for managing ArgoCD application deployments"""
    
    def __init__(self, base_path: str = "ansible-argocd"):
        self.base_path = Path(base_path)
        self.apps_config_dir = self.base_path / "apps"
        self.apps_config_dir.mkdir(exist_ok=True)
    
    def create_app_config(
        self,
        project_name: str,
        repo_name: str,
        deployment: DeploymentConfig,
        owner: str = ""
    ) -> str:
        """
        Generate application configuration file for ArgoCD deployment
        
        Args:
            project_name: Name of the project
            repo_name: Repository name in GitLab
            deployment: Deployment configuration
            owner: Username of the project owner
        
        Returns:
            Path to the generated config file
        """
        app_name = deployment.app_name or project_name
        
        # Use target_port if specified, otherwise default to port
        target_port = deployment.target_port if deployment.target_port is not None else deployment.port
        
        config = {
            "app_name": app_name,
            "app_repo_name": repo_name,
            "app_namespace": deployment.namespace,
            "app_port": deployment.port,
            "app_target_port": target_port,
            "app_replicas": deployment.replicas,
            "app_env_vars": deployment.env_vars or {},
            "owner": owner,
            "enabled": deployment.enabled,
        }
        
        # Save to apps directory
        config_file = self.apps_config_dir / f"{app_name}.yml"
        with open(config_file, "w") as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)
        
        return str(config_file)
    
    def get_app_config(self, app_name: str) -> Optional[Dict]:
        """Load application configuration"""
        config_file = self.apps_config_dir / f"{app_name}.yml"
        if not config_file.exists():
            return None
        
        with open(config_file, "r") as f:
            return yaml.safe_load(f)
    
    def delete_app_config(self, app_name: str) -> bool:
        """Delete application configuration"""
        config_file = self.apps_config_dir / f"{app_name}.yml"
        if config_file.exists():
            config_file.unlink()
            return True
        return False
    
    def list_app_configs(self) -> list[str]:
        """List all application configurations"""
        if not self.apps_config_dir.exists():
            return []
        return [f.stem for f in self.apps_config_dir.glob("*.yml")]
    
    def generate_deployment_vars(self, app_name: str) -> str:
        """
        Generate Ansible extra-vars string for deployment
        
        Returns:
            String suitable for ansible-playbook -e "..."
        """
        config = self.get_app_config(app_name)
        if not config or not config.get("enabled"):
            return ""
        
        vars_dict = {
            "app_name": config["app_name"],
            "app_repo_name": config["app_repo_name"],
            "app_namespace": config["app_namespace"],
            "app_port": config["app_port"],
            "app_replicas": config["app_replicas"],
        }
        
        # Convert to command line format
        return " ".join([f'{k}="{v}"' for k, v in vars_dict.items()])
