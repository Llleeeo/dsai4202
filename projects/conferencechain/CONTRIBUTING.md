# Team collaboration

## Run the project

Use Python 3.10 or newer on Linux/macOS/WSL or native Windows (cross-platform file locking uses `fcntl` on POSIX and `msvcrt` on Windows).

```bash
python3 -m pip install -r requirements.txt
python3 -m conference studio
```

Open `http://127.0.0.1:8765/`. The organizer token is printed in your own terminal. Each clone creates its own `data/studio/` network and credentials. Your teammate's local token and wallets will not work as a login to your network.

## Make changes on a branch

```bash
git pull --ff-only
git switch -c teammate/improvements
```

Edit and test locally, then commit your changes and open a pull request:

```bash
python3 -m unittest discover -v
git add README.md conference tests docs
git diff --cached
git commit -m "Describe the improvement"
git push -u origin teammate/improvements
```

Select only the paths you changed when staging. Keep encrypted wallet files, passwords, organizer tokens and `data/` out of commits. The repository includes public demonstration screenshots and measured evidence under `docs/evidence/`; these use fictional participants and contain no private keys.

## Where to edit

| Area | Files |
| --- | --- |
| Browser layout and text | `conference/v2/static/index.html` |
| Styling and mobile layout | `conference/v2/static/style.css` |
| Browser wallet, signing and interactions | `conference/v2/static/app.js` |
| Local HTTP API and organizer authorization | `conference/v2/app.py` |
| Ledger, signature rules, PoW and difficulty | `conference/v2/ledger.py` |
| Node delivery, offline recovery | `conference/v2/cluster.py` |
| Fixed/adaptive difficulty experiment | `conference/v2/lab.py` |
| Offline evidence validation | `conference/v2/receipt.py` |
| Presentation and technical explanation | `docs/DEMO.md`, `docs/DESIGN.md` |

For the PPT, start from `docs/DEMO.md` and the screenshots in `docs/evidence/`. Use `docs/VALIDATION.md` for actual measured results and their limitations. Do not claim real P2P deployment or proof of physical presence.

## Checks

```bash
python3 -m unittest discover -v
python3 -m conference verify-lab --file docs/evidence/lab-sample.json
python3 -m conference verify-receipt --file docs/evidence/sample-receipt.json
```

For browser changes, the optional Playwright check requires an installed Chrome and `requirements-dev.txt`; see `scripts/qa_studio.py`. The application itself does not require Playwright. Current checks are documented in `docs/VALIDATION.md`.
