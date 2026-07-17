#!/usr/bin/env python3
"""
Migrate state.json to add owner field to legacy data.
Run this ONCE before deploying the updated code.
"""

import json
from pathlib import Path
import sys

STATE_FILE = Path(__file__).parent / "data" / "state.json"
LEGACY_OWNER = "admin"  # Assign legacy data to admin user

def migrate():
    """Add owner field to all components and projects that don't have one."""
    if not STATE_FILE.exists():
        print(f"❌ State file not found: {STATE_FILE}")
        sys.exit(1)
    
    print(f"📂 Reading {STATE_FILE}")
    data = json.loads(STATE_FILE.read_text())
    
    # Track changes
    components_updated = 0
    projects_updated = 0
    
    # Add owner to all components without one
    for component in data.get("components", []):
        if "owner" not in component or not component.get("owner"):
            component["owner"] = LEGACY_OWNER
            print(f"  ✓ Assigned component '{component['name']}' to '{LEGACY_OWNER}'")
            components_updated += 1
    
    # Add owner to all projects without one
    for project_id, project in data.get("projects", {}).items():
        if "owner" not in project or not project.get("owner"):
            project["owner"] = LEGACY_OWNER
            print(f"  ✓ Assigned project '{project.get('name', project_id)}' to '{LEGACY_OWNER}'")
            projects_updated += 1
    
    # Backup original
    backup_file = STATE_FILE.with_suffix(".json.backup")
    backup_file.write_text(STATE_FILE.read_text())
    print(f"\n💾 Backup saved to: {backup_file}")
    
    # Save migrated data
    STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    
    print(f"\n✅ Migration complete!")
    print(f"   - Components updated: {components_updated}")
    print(f"   - Projects updated: {projects_updated}")
    print(f"   - All assigned to owner: '{LEGACY_OWNER}'")
    print(f"\n⚠️  Next steps:")
    print(f"   1. Review the migrated data in {STATE_FILE}")
    print(f"   2. Restart the backend server")
    print(f"   3. Login as '{LEGACY_OWNER}' to see existing deployments")
    print(f"   4. New users will have isolated, empty environments")

if __name__ == "__main__":
    migrate()
