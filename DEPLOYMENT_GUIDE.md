# PARADOX deployment guide

**Release state.** The hosted Docker service passed a temporary-session test on Render Free in Singapore. This guide also explains how to reproduce the deployment. The existing service uses a direct connection to the public GitHub repository, the same settings as the Blueprint and manual deployments. Do not create a second service when updating the existing one. Leave paid options disabled.

## 1. Choose the right application

Share the [independent start page](https://dk2328.github.io/PARADOX/) with visitors. Its four files live in `launch/` and are served from the root of the separate `gh-pages` branch. The video is hosted on GitHub. **Check server** makes one anonymous GET to [health](https://paradox-harbor-demo.onrender.com/api/health) per click. No timer polls the service. The health check describes readiness only. It cannot reserve a slot or check the visitor’s GPU.

For future site updates, preview the folder locally and fast-forward the publishing branch with only the contents of `launch/`. Keep the Docker service on `main`. Updating one does not deploy the other.

| Purpose | Entry point | Data |
|---|---|---|
| Work on your own computer | `start.cmd` on loopback, using `app.main:app` | Persistent local SQLite project |
| Demonstrate to visitors | `app.public_demo:app` with one Uvicorn process and one instance | New temporary SQLite database per browser session |

Use the [dedicated demo entry point](backend/app/public_demo.py) for hosting. It uses a generated Harbor District, the bundled 131,878-byte Random Forest and the same frontend. Three.js renders on the visitor's WebGL 2 device. The server runs Python and Z3 on CPU. It needs neither a server graphics card nor an AI account. Do not upload your working folder, bind-mount it into the host, specify a private database path or put credentials into client configuration.

## 2. Test the temporary service locally

Use [the Windows setup](README.md) if dependencies are missing. In a fresh PowerShell terminal, start in the folder containing this guide. The following launch leaves the regular project alone.

```powershell
Set-Location frontend
npm.cmd run build
Set-Location ..\backend
$env:PARADOX_DEMO_SESSIONS = '3'
.\.venv\Scripts\python.exe -m pytest -q tests/test_public_demo.py
.\.venv\Scripts\python.exe -m uvicorn app.public_demo:app --host 127.0.0.1 --port 8020 --workers 1 --limit-concurrency 24 --timeout-keep-alive 5 --no-proxy-headers --no-access-log
```

Open [the temporary editor](http://127.0.0.1:8020). The top notice should say that saves expire. Check [the health endpoint](http://127.0.0.1:8020/api/health) for `{"status":"ok","mode":"temporary-demo"}`. Stop with Ctrl+C. HTTP is for localhost only. Use HTTPS for all remote visitors and keep the browser and API on the same origin.

**Container test.** Docker was unavailable during release preparation. On a machine with Docker Desktop using Linux containers, run these from the project root after stopping the service on 8020.

```powershell
docker build --platform linux/amd64 -t paradox-demo:local .
docker run --rm --name paradox-demo -p 127.0.0.1:8020:10000 --memory=512m --cpus=0.1 --env-file .env.example paradox-demo:local
```

In a second terminal run `docker stats --no-stream paradox-demo` and `Invoke-RestMethod http://127.0.0.1:8020/api/health`. Run the smoke checks in section 6, including a complete repair. Use `docker stop paradox-demo` to stop. The resource caps approximate a small instance. They cannot predict remote performance.

The [Dockerfile](Dockerfile) runs `npm ci` and `npm run build` in a Node 22 build stage. A Python 3.14 Linux stage installs only [runtime pins](backend/requirements-production.txt), checks dependencies, imports the native solver and starts as an unprivileged user. The [build context](.dockerignore) allows only the requisite sources, frontend manifest, lockfile, icon and model. No training shards, credentials, runtime databases or desktop virtual environments belong in the image. Use Linux x86-64 for the pinned [Z3 distribution](https://pypi.org/project/z3-solver/5.5.0.0/#files).

## 3. Publish a reviewed Git snapshot

For PARADOX itself, the [public repository](https://github.com/Dk2328/PARADOX) and [v1.0.1 release](https://github.com/Dk2328/PARADOX/releases/tag/v1.0.1) already exist. The following steps apply only to a new owner-approved remote.

1. From the repository root run `git status --short --branch`, `git log -1 --stat`, `git remote -v` and `git tag --list`. Review the author identity and tracked files. Confirm that `git ls-files backend/data frontend/node_modules backend/.venv` prints nothing. Confirm that `git ls-files backend/app/intelligence/ml/ranker.json frontend/package-lock.json` lists both files.
2. After approval, create an empty repository named **PARADOX** at [GitHub](https://github.com/new). Select the agreed visibility. Leave initialization, README, ignore file and license generation unchecked. A private source repository can still power a publicly accessible demo. [GitHub repository creation](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)
3. Use the command block below from the existing local Git project. Replace OWNER with the approved account. When an origin already exists, inspect its URL and omit `git remote add` if it points to the expected repository. Stop on any mismatch. Authenticate using the Git credential prompt. Never paste credentials in a URL or commit an environment file. [GitHub remote management](https://docs.github.com/en/get-started/git-basics/managing-remote-repositories)

```powershell
git remote add origin https://github.com/OWNER/PARADOX.git
git remote get-url origin
git push -u origin HEAD:main
git tag --list v1.0.0
```

Push `git push origin v1.0.0` only when that tag exists and its release is approved. If you have only the source ZIP, extract it, open the folder containing this guide, then run `git init -b main`, `git add .` and `git diff --cached --stat`. Review the staged files before `git commit -m "Import reviewed PARADOX source snapshot"`. A source archive carries no Git history.

## 4. Size a small trial

The [Render blueprint](render.yaml) requests one free Docker service and three browser slots. Free services can spin down after 15 minutes of inactivity and lose local writes on restart or redeploy. Review the current plan, outbound traffic, build quotas and any overage settings before creating a service. Cancel if it requires a charge. [Render plan reference](https://render.com/docs/blueprint-spec) and [free-service limits](https://render.com/docs/free)

The following **Windows** measurements came from Uvicorn itself using the release's Python environment. The loopback smoke test opened two cookie jars in succession. Each loaded the model and 76 buildings, ran the Movement violation, evaluated 26 repair candidates, picked the reorder and received an UNSAT certificate. The submitted scenes and a private-file sentinel remained unchanged.

| Process point | Resident working set | Peak through that point |
|---|---:|---:|
| Startup and health check | 76.5 MiB | 76.5 MiB |
| One visitor | 103.7 MiB | 135.0 MiB |
| Two visitor sessions retained | 120.4 MiB | 152.1 MiB |

These measurements support a small trial. Simultaneous searches, large traces, container overhead, Linux native libraries and actual hosted CPU budgets were unmeasured. Check peak memory and timeout rates on the host before inviting users. Reduce `PARADOX_DEMO_SESSIONS` to 1 or keep the demonstration local if jobs fail under load. No paid fallback activates automatically in the application.

## 5. Connect Render

For a new installation, use one method below. For an existing service, see sections 6–8. Keep the workspace free of payment methods to prevent excess usage charges. The live deployment used the manual Docker settings in step 3 and region Singapore.

1. Once website publication is approved, sign into the [Render dashboard](https://dashboard.render.com/) and choose **New → Blueprint**. Grant GitHub access to the selected repository only. Click **Connect**, name the Blueprint, choose branch `main` and use the repository-root `render.yaml`. [Render Blueprint setup](https://render.com/docs/infrastructure-as-code)
2. Verify that the proposed change creates one **Free** web service. No databases, paid disks or extra services are required. If the name is unavailable, choose a unique service name in the YAML, commit and push the revision before retrying. Check the changes for accidental updates to existing resources. Select **Deploy Blueprint** only when the scope and costs are acceptable.
3. For manual configuration choose a Docker web service, root directory **blank**, build context `.`, Dockerfile path `./Dockerfile`, health path `/api/health`, one instance and automatic service deploys off. Leave build and startup overrides blank. Docker uses the image's command. It runs `python -m uvicorn app.public_demo:app --host 0.0.0.0 --port "$PORT" --workers 1 --limit-concurrency 24 --timeout-keep-alive 5 --no-proxy-headers --no-access-log`. Render supplies `PORT`. [Network binding](https://render.com/docs/web-services#port-binding)
4. Set `PARADOX_DEMO_SESSIONS=3`. The allowed range is 1–8. [Example settings](.env.example) show local container defaults. Leave `PARADOX_DB` unset. Never share a host or private volume with the desktop project.
5. Wait for the build and health check. Use the address assigned by Render. Complete section 6 before publishing any link.

## 6. Verify the deployed URL

- In a standard browser window, open the assigned HTTPS address and append `/api/health`. Confirm both `status` and `mode` as in section 2. If the mode is absent, stop the service and check its entry point.
- Open the root page. Confirm the temporary notice, the 76-building district, camera control and model availability under **Intelligence Studio → ML Laboratory**.
- Edit BLD-001, choose **Save**, then reload the same window. The edit should remain while the session is active. Open a private browser profile and verify it starts from the original preset. Tabs sharing a cookie use the same project.
- In one profile choose **Paradox Chamber → Built-in demos → Movement → Run Analysis → Generate Repairs → Find repairs**. Select the reorder, click **Verify repair**, then **Run formal verification**. Confirm scope and solver outcome. Preview on a building and cancel. In the other profile check that the first profile's certificates and repair history are absent.
- Test starting and cancelling a search. Check service memory and logs. Verify that `/openapi.json` is unavailable. Test a restart with sample data and confirm that the next page load opens a new project.

## 7. Request controls and troubleshooting

The service assigns an opaque, HTTP-only, SameSite Strict session cookie, marked Secure on the public HTTPS host. Tabs share a temporary SQLite directory within one browser session. Idle sessions expire after two minutes of viewing or ten minutes after a successful write. Cleanup runs every 15 seconds and on admission, protecting active requests and running jobs. **End session** releases the editor across tabs. A restart invalidates all sessions. Use synthetic data only and export copies before leaving. The [interactive preview and film](https://dk2328.github.io/PARADOX/) require no server session.

Each minute the demo allows up to 300 API requests, 60 writes, 18 intelligence writes and six analysis, repair or verification job submissions per session. The process-wide limits are three times these values. Health checks and static resources are separate. Submitted JSON is capped at 1 MiB, with an eight-second body timeout and at most 100 buildings and 400 actions per submitted snapshot. Most writes stop once a visitor database reaches 32 MiB. This is a pre-write check, so a transaction may exceed the threshold. Search caps include 128 failure probes, 1,000 ms for the failure solver, 48 repair candidates with eight probes and a 700 ms optimizer, and 64 numerical verification samples with a 3,000 ms method budget. Execution budgets are cooperative. For wider exposure use edge traffic controls, monitoring and admission limits. A small anonymous process cannot guarantee capacity under abuse.

| Symptom | Action |
|---|---|
| 401 | Reload to begin a fresh temporary session. Check browser cookie settings. |
| 403 | Use one HTTPS host for UI and API. Preserve the original Host header through the proxy. |
| 408, 413, 415 or 422 | Check the request size, upload duration, JSON content type, input validity and declared limits. |
| 429 | Wait one minute and reduce concurrent work. |
| 502 | If Render supplies the page before the editor opens, use the independent video and retry later. Save the request ID and UTC time. Check Render events, active instance logs, the routing header and health. Escalate persistent no-deploy responses to Render with that evidence. |
| 503 | Full visitor slots or an unavailable service. Offer the walkthrough or local install. A successful health response does not guarantee capacity. |
| Missing UI | Confirm the image includes the Vite production bundle and routes the root to FastAPI. |
| Missing ranker or Z3 | Verify the JSON artifact and runtime dependency pins made it into the image. |

## 8. Update or withdraw

Run local checks, review changes and push only approved updates. Select **Manual Deploy → Deploy latest commit** for ordinary service updates. Changes to the Blueprint itself may also sync managed configuration, so review them before pushing. Confirm the new health and workflow checks after each deployment. To roll back choose a known good commit in the deploy menu. To withdraw the demo, disable or remove the service from the provider dashboard and remove its links from your portfolio. [Render deployment controls](https://render.com/docs/deploys)
