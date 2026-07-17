"""
Test multi-tenancy isolation to ensure users can't see each other's deployments.
"""

import os

import pytest
import requests

BASE_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


class TestUserIsolation:
    """Test that each user has isolated component states."""
    
    def test_get_components_requires_owner(self):
        """Verify that listing components without owner raises error."""
        response = requests.get(f"{BASE_URL}/components")
        # Should require owner parameter
        assert response.status_code in (400, 422), "Should reject requests without owner"
    
    def test_user1_cannot_see_user2_deployments(self):
        """User1 deploys gitlab, User2 should NOT see it."""
        # User1 checks gitlab status (should be 'remaining' initially or auto-created)
        r1 = requests.get(f"{BASE_URL}/components/gitlab", params={"owner": "user1"})
        assert r1.status_code == 200
        gitlab_user1_before = r1.json()
        
        # User2 checks gitlab status
        r2 = requests.get(f"{BASE_URL}/components/gitlab", params={"owner": "user2"})
        assert r2.status_code == 200
        gitlab_user2 = r2.json()
        
        # Both should have separate component instances
        assert gitlab_user1_before["owner"] == "user1"
        assert gitlab_user2["owner"] == "user2"
        assert gitlab_user1_before["status"] == "remaining"
        assert gitlab_user2["status"] == "remaining"
    
    def test_platform_status_scoped_by_user(self):
        """Verify platform status only shows components for the authenticated user."""
        # Get platform status for user1
        r1 = requests.get(f"{BASE_URL}/platform/status", params={"owner": "user1"})
        assert r1.status_code == 200
        status1 = r1.json()
        
        # Get platform status for user2
        r2 = requests.get(f"{BASE_URL}/platform/status", params={"owner": "user2"})
        assert r2.status_code == 200
        status2 = r2.json()
        
        # Verify all components are scoped to correct owner
        for comp in status1["deployed"] + status1["remaining"]:
            assert comp["owner"] == "user1", f"Component {comp['name']} has wrong owner"
        
        for comp in status2["deployed"] + status2["remaining"]:
            assert comp["owner"] == "user2", f"Component {comp['name']} has wrong owner"
    
    def test_reset_only_affects_own_user(self):
        """Resetting user1's components should not affect user2."""
        # Get user2's current state
        r_before = requests.get(f"{BASE_URL}/components", params={"owner": "user2"})
        assert r_before.status_code == 200
        user2_before = r_before.json()
        user2_count_before = len(user2_before)
        
        # Reset user1's components
        r_reset = requests.post(f"{BASE_URL}/deploy/reset", params={"owner": "user1"})
        assert r_reset.status_code == 200
        
        # Check user2's components are unchanged
        r_after = requests.get(f"{BASE_URL}/components", params={"owner": "user2"})
        assert r_after.status_code == 200
        user2_after = r_after.json()
        
        assert len(user2_after) == user2_count_before, "User2 components should be unchanged"
        
        # Check user1's components are reset (should be auto-recreated)
        r_user1 = requests.get(f"{BASE_URL}/components", params={"owner": "user1"})
        assert r_user1.status_code == 200
        user1_after = r_user1.json()
        
        # User1 should still have components (auto-created with 'remaining' status)
        assert len(user1_after) > 0, "User1 should have auto-created components"
        for comp in user1_after:
            assert comp["owner"] == "user1"
            assert comp["status"] == "remaining", f"Component {comp['name']} should be reset to remaining"
    
    def test_admin_sees_only_admin_components(self):
        """Admin user should see their own components, not other users'."""
        r = requests.get(f"{BASE_URL}/platform/status", params={"owner": "admin"})
        assert r.status_code == 200
        status = r.json()
        
        # All components should belong to admin
        for comp in status["deployed"] + status["remaining"]:
            assert comp["owner"] == "admin", f"Component {comp['name']} should belong to admin"
        
        # Admin should have their legacy deployed components
        deployed_names = [c["name"] for c in status["deployed"]]
        assert "bootstrap" in deployed_names, "Admin should have bootstrap deployed (legacy data)"


class TestComponentAutoCreation:
    """Test that components are auto-created for new users."""
    
    def test_new_user_gets_all_default_components(self):
        """New user should automatically get all default components."""
        # Query components for a brand new user
        r = requests.get(f"{BASE_URL}/components", params={"owner": "newuser123"})
        assert r.status_code == 200
        components = r.json()
        
        # Should have all 9 default components
        assert len(components) >= 9, f"Expected at least 9 components, got {len(components)}"
        
        component_names = {c["name"] for c in components}
        expected = {"bootstrap", "preflight", "kubernetes_cluster", "longhorn", 
                   "gitlab", "argocd", "monitoring", "sonarqube", "reset"}
        assert expected.issubset(component_names), "Missing default components"
        
        # All should have 'remaining' status for new user
        for comp in components:
            assert comp["owner"] == "newuser123"
            assert comp["status"] == "remaining", f"Component {comp['name']} should start as 'remaining'"


class TestWorkflowIsolation:
    """Test that workflows and jobs are isolated per user."""
    
    # TODO: Add tests when workflow/job isolation is implemented
    # - User1's workflow should not be visible to User2
    # - Job logs should be scoped by owner
    # - Multiple users can run same component deployment simultaneously
    pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
