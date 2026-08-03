#!/usr/bin/env python3
"""
Quick test to verify user data persistence is working correctly.
This script simulates creating data for different users and verifying it persists.
"""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from app.services.state_service import StateService

def test_persistence():
    print("🧪 Testing User Data Persistence")
    print("=" * 80)
    
    repo_root = Path(__file__).parent
    state_service = StateService(repo_root)
    
    # Test 1: Ensure components for user1
    print("\n✅ Test 1: Initialize components for user1")
    state_service._ensure_user_components("user1")
    user1_components = state_service.list_components(owner="user1")
    print(f"   User1 has {len(user1_components)} components")
    assert len(user1_components) > 0, "User1 should have components"
    
    # Test 2: Ensure components for user2
    print("\n✅ Test 2: Initialize components for user2")
    state_service._ensure_user_components("user2")
    user2_components = state_service.list_components(owner="user2")
    print(f"   User2 has {len(user2_components)} components")
    assert len(user2_components) > 0, "User2 should have components"
    
    # Test 3: Mark a component as deployed for user1
    print("\n✅ Test 3: Deploy kubernetes for user1")
    state_service.mark_running("k8s", "job-test-123", owner="user1")
    state_service.mark_job_result("k8s", success=True, job_id="job-test-123", owner="user1")
    
    # Test 4: Verify user1's kubernetes is deployed, but user2's is not
    print("\n✅ Test 4: Verify isolation between users")
    user1_k8s = state_service.get_component("kubernetes_cluster", owner="user1")
    user2_k8s = state_service.get_component("kubernetes_cluster", owner="user2")
    
    print(f"   User1 kubernetes status: {user1_k8s['status']}")
    print(f"   User2 kubernetes status: {user2_k8s['status']}")
    
    assert user1_k8s["status"] == "deployed", "User1's kubernetes should be deployed"
    assert user2_k8s["status"] == "remaining", "User2's kubernetes should still be remaining"
    
    # Test 5: Create projects for each user
    print("\n✅ Test 5: Create projects for each user")
    
    proj1 = state_service.create_project(
        name="user1-app",
        repo_url="http://gitlab/user1/app.git",
        branch="main",
        stages=[],
        owner="user1"
    )
    print(f"   Created project for user1: {proj1.name} (ID: {proj1.id})")
    
    proj2 = state_service.create_project(
        name="user2-app",
        repo_url="http://gitlab/user2/app.git",
        branch="main",
        stages=[],
        owner="user2"
    )
    print(f"   Created project for user2: {proj2.name} (ID: {proj2.id})")
    
    # Test 6: Verify project isolation
    print("\n✅ Test 6: Verify project isolation")
    user1_projects = state_service.list_projects(owner="user1")
    user2_projects = state_service.list_projects(owner="user2")
    
    print(f"   User1 has {len(user1_projects)} project(s)")
    print(f"   User2 has {len(user2_projects)} project(s)")
    
    assert len(user1_projects) == 1, "User1 should have 1 project"
    assert len(user2_projects) == 1, "User2 should have 1 project"
    assert user1_projects[0].name == "user1-app", "User1's project should be user1-app"
    assert user2_projects[0].name == "user2-app", "User2's project should be user2-app"
    
    # Test 7: Reload state service and verify persistence
    print("\n✅ Test 7: Reload state service and verify persistence")
    state_service2 = StateService(repo_root)
    
    reloaded_user1_components = state_service2.list_components(owner="user1")
    reloaded_user1_projects = state_service2.list_projects(owner="user1")
    reloaded_user1_k8s = state_service2.get_component("kubernetes_cluster", owner="user1")
    
    print(f"   After reload, user1 has {len(reloaded_user1_components)} components")
    print(f"   After reload, user1 has {len(reloaded_user1_projects)} project(s)")
    print(f"   After reload, user1's kubernetes status: {reloaded_user1_k8s['status']}")
    
    assert len(reloaded_user1_components) == len(user1_components), "Component count should persist"
    assert len(reloaded_user1_projects) == len(user1_projects), "Project count should persist"
    assert reloaded_user1_k8s["status"] == "deployed", "Kubernetes deployment status should persist"
    
    print("\n" + "=" * 80)
    print("✅ ALL TESTS PASSED! User data persistence is working correctly.")
    print("\n📊 Summary:")
    print(f"   • State file location: {state_service.state_file}")
    print(f"   • Total components tracked: {len(state_service.component_states)}")
    print(f"   • Total projects tracked: {len(state_service.projects)}")
    print(f"   • Users tested: user1, user2")
    print("\n💡 To debug state file contents, run: python backend/debug_state.py")

if __name__ == "__main__":
    try:
        test_persistence()
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
