#!/usr/bin/env python3
"""
Debug script to inspect the state.json file and verify user data persistence.
Usage: python backend/debug_state.py
"""

import json
from pathlib import Path

# Find the state file
repo_root = Path(__file__).resolve().parents[1]
state_file = repo_root / "backend" / "data" / "state.json"

print(f"State file location: {state_file}")
print(f"State file exists: {state_file.exists()}")
print("-" * 80)

if state_file.exists():
    try:
        with open(state_file, "r") as f:
            data = json.load(f)
        
        print(f"\n📊 STATE FILE SUMMARY")
        print("=" * 80)
        
        # Components
        components = data.get("components", [])
        print(f"\n🔧 COMPONENTS: {len(components)} total")
        print("-" * 80)
        
        # Group by owner
        by_owner = {}
        for comp in components:
            owner = comp.get("owner", "(no owner)")
            if owner not in by_owner:
                by_owner[owner] = []
            by_owner[owner].append(comp)
        
        for owner, comps in sorted(by_owner.items()):
            print(f"\n👤 Owner: {owner}")
            deployed = [c for c in comps if c.get("status") == "deployed"]
            print(f"   • Total components: {len(comps)}")
            print(f"   • Deployed: {len(deployed)}")
            print(f"   • Components: {', '.join(c['name'] for c in comps)}")
            if deployed:
                print(f"   • Deployed components: {', '.join(c['name'] for c in deployed)}")
        
        # Projects
        projects = data.get("projects", {})
        print(f"\n\n📁 PROJECTS: {len(projects)} total")
        print("=" * 80)
        
        if projects:
            # Group by owner
            proj_by_owner = {}
            for pid, proj in projects.items():
                owner = proj.get("owner", "(no owner)")
                if owner not in proj_by_owner:
                    proj_by_owner[owner] = []
                proj_by_owner[owner].append(proj)
            
            for owner, projs in sorted(proj_by_owner.items()):
                print(f"\n👤 Owner: {owner}")
                print(f"   • Total projects: {len(projs)}")
                for proj in projs:
                    deploy_status = "✅ Deployed" if proj.get("deployment", {}).get("enabled") else "❌ Not deployed"
                    print(f"   • {proj['name']} - {proj['repo_url']} ({deploy_status})")
        else:
            print("   (No projects created yet)")
        
        print("\n" + "=" * 80)
        print("✅ State file loaded successfully!")
        
    except json.JSONDecodeError as e:
        print(f"❌ ERROR: Invalid JSON in state file: {e}")
    except Exception as e:
        print(f"❌ ERROR: {e}")
else:
    print("❌ State file does not exist. Create it by:")
    print("   1. Starting the backend: uvicorn backend.app.main:app --reload --port 8000")
    print("   2. Logging in to the frontend")
    print("   3. Creating a project or deploying a component")
