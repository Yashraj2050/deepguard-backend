# DeepGuard (Option 3: Split Frontend + Backend)

- Backend: Flask API, deploy on Render (or Railway).
- Frontend: Static HTML, deploy on GitHub Pages.

## Run locally
```bash
cd deepguard-backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:5000/healthz
```
Then serve the frontend (edit BACKEND_URL inside `index.html`):
```bash
cd ../deepguard-frontend
python -m http.server 8080
# open http://127.0.0.1:8080
```
