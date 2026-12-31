# Grid.View

Grid.View is a Python Flask marketplace for renting cameras, computers, audio gear, phones, lighting, tools, and other useful equipment. It includes a responsive web experience that can be installed on phones as a Progressive Web App.

The default market is India and listing prices are shown in INR (₹). Set `GRIDVIEW_REGION` and `GRIDVIEW_CURRENCY` to change the display market and currency code. Changing the currency label does not convert existing prices; amounts are stored as entered.

GPS is enabled by default. The browser requests location only after someone presses a “Near me” or “Add private GPS pin” button. Nearby search uses GPS-tagged listings within 50 km by default; set `GRIDVIEW_GPS_ENABLED=false` to disable it or `GRIDVIEW_GPS_RADIUS_KM` to change the radius. Exact listing coordinates are stored privately and never rendered on public listing pages. Deployed sites need HTTPS for browser geolocation; localhost is allowed for development.

Owners can upload a JPG, PNG, or WebP gadget photo while publishing or editing a listing. Grid.View converts it to WebP and displays it automatically on the listing card and detail page. Photos are stored outside the source tree in `instance/listing_uploads` and served through the app. Set `GRIDVIEW_UPLOAD_FOLDER` to a persistent storage path when deploying.

## Install and run

Python 3.9 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install .
export GRIDVIEW_SECRET_KEY="replace-with-a-long-random-secret"
grid-view
```

Open `http://127.0.0.1:5000`. `python app.py` also starts the development server. SQLite data is stored in Flask's instance directory. Set `DATABASE_URL` to use a different SQLAlchemy database URL. For deployment, use a production WSGI server and HTTPS.

## Container deployment

Copy `.env.example` to `.env` and replace `GRIDVIEW_SECRET_KEY` with a long random value. Then run:

```bash
docker compose up --build
```

Open `http://localhost:8000`. Docker keeps the database, public listing photos, and private verification files in the `gridview_data` volume. When deploying behind HTTPS, set `GRIDVIEW_COOKIE_SECURE=true` and attach a persistent volume at `/data`.
The deployment health endpoint is `GET /healthz`.

## Railway setup

Railway detects the root `Dockerfile`. Attach a persistent volume mounted at `/data`, set `GRIDVIEW_SECRET_KEY` to a random secret and set `GRIDVIEW_ADMIN_EMAILS` to the reviewer email. The container configures the instance, photo, and verification paths under `/data`. Generate a public service domain in Railway after the first deploy. For users in India, Railway’s currently listed Asia-Pacific deployment region is Singapore.

## Main features

- Create an account, browse and search listings, and publish or pause your own gear.
- Request date based rentals. Overlapping pending, accepted, and active reservations are blocked.
- Owners accept requests and verify pickup and return with one time codes shown to the renter.
- Buyers must complete KYC details, submit an ID document, and submit a selfie for face matching before requesting rentals.
- Configure `GRIDVIEW_ADMIN_EMAILS` as a comma separated list of reviewer email addresses. Reviewers get a verification queue where they can access submitted files and approve or request a resubmission.
- Layout adapts to phones and supports installation as a PWA.

## Verification and sensitive documents

The app implements an operator reviewed verification workflow. The face check is a reviewer comparing the submitted selfie with the submitted ID photo; it is not Apple Face ID or automated biometric recognition. Private uploads are placed outside the public static directory and are only downloadable by configured reviewers. Set a strong secret, restrict server access and backups, use HTTPS, and define a retention/deletion policy before handling real customer documents. This starter does not integrate an identity vendor or provide regulated KYC/compliance certification.

Payment processing is not included yet. The current booking flow reserves dates and verifies physical pickup and return, but it does not charge customers or transfer money to owners.

## Package layout

`gridview/` contains the Flask Python package, templates, and static assets. `pip install .` installs the `grid-view` command.
