# FastAPI backend — DevOps Platform API

Backend unique pour le dashboard Streamlit. Toutes les exécutions Ansible sont
lancées en **arrière-plan** (thread + `ansible-playbook`), l'API renvoie tout
de suite un `job_id` (ou `workflow_id`), et Streamlit peut ensuite **poller**
le statut et les logs en direct pendant que le playbook tourne.

## Lancer en local

```bash
cd backend
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Docs interactives auto-générées : `http://localhost:8000/docs`

## Concepts

- **Job** : une exécution d'un `ansible-playbook site.yml` dans un dossier
  `ansible-*`. Statuts : `queued` → `running` → `success` | `failed`.
  Les logs (stdout+stderr) sont accumulés ligne par ligne pendant que le
  process tourne, et aussi écrits sur disque dans `backend/data/job_logs/`.
- **Workflow** : une chaîne séquentielle de jobs (utilisé pour la création du
  cluster : `bootstrap` → `preflight` → `k8s`). S'arrête au premier job en échec.
- **Component state** : statut persistant (`remaining` / `running` /
  `deployed` / `failed`) de chaque brique de la plateforme, mis à jour
  automatiquement à la fin de chaque job. Persisté dans
  `backend/data/state.json` (survit à un redémarrage du backend).
- **Project / Pipeline** : projets suivis par la plateforme, chacun avec une
  liste d'étapes (`pipeline`) et des problèmes détectés (`issues`) générés
  automatiquement quand une étape passe à `failed`.

## Endpoints

### Général
- `GET /` → bannière + racine du repo détectée
- `GET /health` → healthcheck

### Tab 1 — Création du cluster (inventaire + workflow)
- `GET /inventory` → contenu actuel de `inventory/hosts.yml` (brut + parsé)
- `POST /inventory` → génère/écrase `inventory/hosts.yml` à partir d'un
  formulaire structuré (control-plane, workers, user/clé SSH, affectation
  optionnelle des outils à un worker précis)
- `POST /cluster/create` → démarre le workflow `bootstrap → preflight → k8s`
  (ou une liste personnalisée) en arrière-plan, renvoie un `workflow_id`
- `GET /workflows/{workflow_id}` → statut du workflow + liste des jobs
  (avec statut de chacun) pour affichage step-by-step dans Streamlit

### Tabs GitLab / SonarQube / ArgoCD / Longhorn / Monitoring / Reset
- `POST /deploy/{component}` → démarre le playbook du composant en
  arrière-plan (`component` ∈ `bootstrap, preflight, k8s, longhorn, gitlab,
  argocd, monitoring, sonarqube, reset`), renvoie un `job_id`

### Suivi des jobs (logs en direct pour corriger les problèmes)
- `GET /jobs?component=gitlab` → liste des jobs (résumé, sans les logs)
- `GET /jobs/{job_id}` → détail complet du job, y compris toutes les lignes
  de logs accumulées jusqu'ici
- `GET /jobs/{job_id}/logs?offset=120` → uniquement les nouvelles lignes
  depuis `offset` (pratique pour un polling léger toutes les 1-2s pendant
  que le job tourne, sans retélécharger tout le log à chaque fois)

### Tab "Vue d'ensemble" (déployé / restant)
- `GET /platform/status` → `{deployed: [...], remaining: [...], summary}`
- `GET /components` → état détaillé de chaque brique
- `GET /components/{name}` → état d'une brique précise

### Tab "Projet" (pipeline + détection de problèmes)
- `GET /projects` / `POST /projects` → lister / créer un projet (nom, repo,
  branche, liste d'étapes du pipeline)
- `GET /projects/{project_id}` → détail (pipeline + issues)
- `PATCH /projects/{project_id}/stages/{stage_name}` → met à jour le statut
  d'une étape (`pending/running/success/failed` + détails). Si une étape
  passe à `failed`, une `issue` est générée automatiquement avec une
  suggestion de correction (remediation) adaptée au nom de l'étape.

## Notes d'intégration Streamlit

- Après `POST /cluster/create` ou `POST /deploy/{component}`, garder l'id
  renvoyé en `st.session_state`, puis faire un `st.rerun()` périodique (ou une
  boucle avec `time.sleep`) qui appelle `GET /jobs/{id}` ou
  `GET /workflows/{id}` pour rafraîchir une barre de progression et une zone
  de logs (`st.code(...)`) jusqu'à `status in ("success", "failed")`.
- Le CORS est ouvert (`allow_origins=["*"]`) pour simplifier le dev local
  Streamlit ↔ FastAPI ; à restreindre en production.
