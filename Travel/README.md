# Multi-Day Hikes Map

## What It Does

This project shows Australian multi-day hikes on a local interactive map in your browser. You can browse hikes, search them, filter them, and view route lines when route data exists.

## How To Run It

Run:

```powershell
python app.py
```

This will copy the JSON data from `data/` into `static/`, start a local server, and open the site in your browser.

## What Each File Does

- `app.py` starts the local web server, copies JSON files from `data/` to `static/`, and opens the app in a browser.
- `build_hike_prompt_packet.py` creates text and PDF prompt packets from the hike data.
- `generate_routes_with_openai.py` generates or updates hike route records using the OpenAI API.
- `image_search.py` is currently empty.
- `README.md` explains what the project does, how to run it, and what each file does.
- `data/hikes.json` stores the main hike records shown in the app.
- `data/routes.json` stores route geometry and route metadata for hikes.
- `static/index.html` is the main page for the browser app.
- `static/app.js` contains the frontend map and filtering logic.
- `static/styles.css` contains the app styling.
- `static/hikes.json` is the browser-served copy of the hike data.
- `static/routes.json` is the browser-served copy of the route data.
- `static/favicon.svg` is a favicon for the site.
- `static/globe-favicon.svg` is an alternate globe favicon asset.
- `hike-route-prompts.txt` is a generated text file of route-building prompts.
- `hike-route-prompts.pdf` is a generated PDF version of the route-building prompts.
- `app_check.pyc.2197310355440` is a compiled Python artifact.
- `__pycache__/` contains compiled Python cache files.
