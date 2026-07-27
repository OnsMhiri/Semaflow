import time

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["message"] == "SemaFlow API is running"


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_platform_status_endpoint() -> None:
    response = client.get("/platform/status", params={"owner": "admin"})
    assert response.status_code == 200
    data = response.json()
    assert "deployed" in data
    assert "remaining" in data


def test_components_endpoint() -> None:
    response = client.get("/components", params={"owner": "admin"})
    assert response.status_code == 200
    names = [c["name"] for c in response.json()]
    assert "kubernetes_cluster" in names
    assert "gitlab" in names


def test_inventory_write_and_read() -> None:
    payload = {
        "control_plane": {"name": "controlplane", "ip": "10.0.0.10"},
        "workers": [
            {"name": "worker1", "ip": "10.0.0.11"},
            {"name": "worker2", "ip": "10.0.0.12"},
        ],
        "ssh_user": "root",
        "ssh_private_key_file": "~/.ssh/id_rsa",
    }
    response = client.post("/inventory", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert "controlplane" in body["raw_yaml"]

    get_response = client.get("/inventory")
    assert get_response.status_code == 200
    assert "worker1" in get_response.json()["raw_yaml"]


def test_deploy_component_missing_ansible_binary_still_creates_job() -> None:
    # ansible-playbook is very unlikely to be installed in the test sandbox;
    # the job should still be created and eventually marked as failed rather
    # than raising an exception.
    response = client.post("/deploy/gitlab")
    assert response.status_code == 200
    job = response.json()
    assert job["component"] == "gitlab"
    job_id = job["id"]

    for _ in range(20):
        detail = client.get(f"/jobs/{job_id}").json()
        if detail["status"] in ("success", "failed"):
            break
        time.sleep(0.1)

    detail = client.get(f"/jobs/{job_id}").json()
    assert detail["status"] in ("success", "failed")
    assert detail["id"] == job_id


def test_deploy_invalid_component_returns_422() -> None:
    response = client.post("/deploy/not-a-real-component")
    assert response.status_code == 422


def test_create_and_get_project() -> None:
    payload = {
        "name": "sample-project",
        "repo_url": "https://github.com/example/repo.git",
        "branch": "main",
        "stages": ["build", "test", "deploy"],
    }

    create_response = client.post("/projects", json=payload)
    assert create_response.status_code == 200
    project = create_response.json()
    assert project["name"] == "sample-project"

    get_response = client.get(f"/projects/{project['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "sample-project"


def test_stage_update_generates_issue_on_failure() -> None:
    payload = {
        "name": "another-project",
        "repo_url": "https://gitlab.com/example/repo.git",
        "branch": "main",
        "stages": ["build", "test", "deploy"],
    }
    project = client.post("/projects", json=payload).json()

    response = client.patch(
        f"/projects/{project['id']}/stages/test",
        json={"status": "failed", "details": "Unit test suite failed: 3 tests broken"},
    )
    assert response.status_code == 200
    updated = response.json()
    stage = next(s for s in updated["pipeline"] if s["name"] == "test")
    assert stage["status"] == "failed"
    assert len(updated["issues"]) == 1
    assert updated["issues"][0]["stage"] == "test"
