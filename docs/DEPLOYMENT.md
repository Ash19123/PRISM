# Hosted showcase

The hosted version is **read-only**: it serves the dashboard and API over the recorded run in `artifacts/`.
Starting a generation run needs Docker and Harbor, so it is disabled there (`PRISM_READ_ONLY=1`, API returns 403).

## Render
1. Sign in at https://render.com with GitHub.
2. New → Blueprint → select this repository → Apply (`render.yaml` does the configuration).
   Alternative: New → Web Service → this repository → Language **Docker**, branch `main`, instance type **Free**.
3. Open the `https://<name>.onrender.com` URL shown after the deploy finishes.

## Run the same image locally
```
docker build -t prism-showcase .
docker run --rm -p 8010:8000 prism-showcase
```
