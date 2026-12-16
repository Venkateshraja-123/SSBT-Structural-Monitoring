# SSBT Digital Twin Web App

This app integrates the uploaded Kaggle notebook's advanced 3D bridge visualization style with:
- Load and stiffness controls
- 3D bridge scene with towers, cables, road, trees, ship, vehicles and S1-S6 markers
- Construction / commissioning / operation baseline transfer
- Simulated sensor readings and deviation status
- Monitoring history and CSV download

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Run: `pip install -r requirements.txt`
4. Run: `streamlit run app.py`

## Deploy to one shareable link
1. Create a GitHub repository.
2. Upload `app.py` and `requirements.txt` to the repository root.
3. Open https://share.streamlit.io/
4. Sign in with GitHub and choose the repository, branch `main`, and main file `app.py`.
5. Deploy. Streamlit Community Cloud will provide a public URL.

## Important limitations
The sensor readings are simulated. The 3D bending is exaggerated for visual clarity. The simplified beam calibration is not a validated structural model of the displayed cable-stayed bridge. This is an academic demonstration, not a real bridge safety tool.
